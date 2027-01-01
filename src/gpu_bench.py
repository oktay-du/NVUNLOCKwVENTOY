"""Opt-in GPU measurements. No clocks, drivers or firmware are changed."""
import argparse
import importlib
import json
import math
from pathlib import Path
import statistics
import sys

KERNEL = r"""
// The input table contains finite positive E4M3FN magnitudes, 0 through 126.
// Both paths use the same reduction order and FP32 arithmetic.
__kernel void gemv(__global const float *weights, __global const uchar *packed,
                   __constant const float *lut, __global const float *vector,
                   __global float *out, int size, int compressed) {
    int row = get_global_id(0);
    float sum = 0.0f;
    for (int k = 0; k < size; ++k) {
        int pos = row + size*k;
        float w;
        if (compressed) {
            uchar bits = packed[pos];
            w = lut[bits & 127] * ((bits & 128) ? -1.0f : 1.0f);
        } else {
            w = weights[pos];
        }
        sum = fma(w, vector[k], sum);
    }
    out[row] = sum;
}
"""


def magnitudes():
    return [math.ldexp(i, -9) if i < 8 else math.ldexp(1 + (i % 8) / 8, (i >> 3) - 7)
            for i in range(127)]


def pack(np, weights):
    lut = np.array(magnitudes(), dtype=np.float32)
    boundaries = (lut[:-1] + lut[1:]) * 0.5
    bits = np.searchsorted(boundaries, np.abs(weights)).astype(np.uint8)
    bits |= np.signbit(weights).astype(np.uint8) << 7
    return bits, lut


def result(ms, operations, error, tolerance):
    median = statistics.median(ms)
    if not math.isfinite(error) or error > tolerance or not 0 < median < 60000:
        return {"skipped": "Sample verification or timing failed"}
    return {"ms": median, "gflops": operations / median / 1e6,
            "relative_l2_error": error, "samples": len(ms)}


def opencl(size, index):
    np = importlib.import_module("numpy")
    cl = importlib.import_module("pyopencl")
    devices = [d for p in cl.get_platforms() for d in p.get_devices(device_type=cl.device_type.GPU)]
    if index >= len(devices):
        raise ValueError("OpenCL GPU index unavailable")
    dev = devices[index]
    if dev.max_mem_alloc_size < size**2*4 or dev.global_mem_size < size**2*12:
        raise ValueError("Choose a smaller matrix")
    ctx = cl.Context([dev])
    queue = cl.CommandQueue(ctx, properties=cl.command_queue_properties.PROFILING_ENABLE)
    kernel = cl.Program(ctx, KERNEL).build().gemv
    rng = np.random.default_rng(17)
    weights = rng.standard_normal((size, size), dtype=np.float32)
    vector = rng.standard_normal(size, dtype=np.float32)
    bits, lut = pack(np, weights)
    exact = weights[:, :32].astype(np.float64).T @ vector
    rounded = lut[bits[:, :32] & 127] * np.where(bits[:, :32] & 128, -1., 1.)
    reference = rounded.T @ vector
    flags = cl.mem_flags
    inputs = [cl.Buffer(ctx, flags.READ_ONLY | flags.COPY_HOST_PTR, hostbuf=a)
              for a in (weights, bits, lut, vector)]
    out = np.empty_like(vector)
    dest = cl.Buffer(ctx, flags.WRITE_ONLY, out.nbytes)
    cases = {}
    for mode, label in enumerate(("FP32 GEMV", "E4M3 storage / FP32 GEMV")):
        times = []
        for _ in range(9):
            event = kernel(queue, (size,), None, *inputs, dest, np.int32(size), np.int32(mode))
            event.wait()
            times.append((event.profile.end - event.profile.start) / 1e6)
        cl.enqueue_copy(queue, out, dest).wait()
        expected = reference if mode else exact
        error = float(np.linalg.norm(out[:32]-expected) / np.linalg.norm(expected))
        cases[label] = result(times[2:], 2*size**2, error, 0.001)
    return dict(gpu=dev.name.strip(), runtime=dev.version, driver=dev.driver_version,
                weight_bytes=[weights.nbytes, bits.nbytes],
                quantization_error=float(np.linalg.norm(reference-exact)/np.linalg.norm(exact)),
                cases=cases)


def cuda_case(t, n, mode):
    rng = t.Generator(device="cuda").manual_seed(17)
    dtype = t.float8_e4m3fn if mode else t.float16
    a, b = [t.randn((n, n), device="cuda", dtype=t.float16, generator=rng).to(dtype)
            for _ in range(2)]
    b = b.T
    scale = t.ones((), device="cuda", dtype=t.float32)

    def multiply():
        if mode:
            return t._scaled_mm(a, b, scale_a=scale, scale_b=scale,
                                out_dtype=t.bfloat16 if mode == 2 else t.float32,
                                use_fast_accum=False)
        return t.mm(a, b, out_dtype=t.float32)

    start, stop = [t.cuda.Event(enable_timing=True) for _ in range(2)]
    timings = []
    for _ in range(9):
        start.record()
        output = multiply()
        stop.record()
        stop.synchronize()
        timings.append(start.elapsed_time(stop))
    expected = a[:16].float().double() @ b[:, :16].float().double()
    error = (output[:16, :16].double()-expected).norm() / expected.norm()
    return result(timings[2:], 2*n**3, float(error), 0.01 if mode == 2 else 0.001)


def cuda(size, index):
    t = importlib.import_module("torch")
    if not t.version.cuda or not t.cuda.is_available() or index >= t.cuda.device_count():
        raise ValueError("CUDA PyTorch and a valid NVIDIA GPU index are required")
    with t.cuda.device(index), t.inference_mode():
        if t.cuda.mem_get_info()[0] < 24*size**2:
            raise ValueError("Insufficient free GPU memory")
        cases = {}
        for mode, label in enumerate(("FP16 to FP32", "E4M3 to FP32", "E4M3 to BF16")):
            if mode and t.cuda.get_device_capability(index) < (8, 9):
                cases[label] = {"skipped": "Requires compute capability 8.9 or higher"}
                continue
            try:
                cases[label] = cuda_case(t, size, mode)
            except (TypeError, AttributeError, RuntimeError) as exc:
                cases[label] = {"skipped": f"Unsupported operation or runtime error ({type(exc).__name__})"}
        return dict(gpu=t.cuda.get_device_name(index), runtime=f"torch {t.__version__} CUDA {t.version.cuda}",
                    driver="unrecorded", cases=cases)


def read(path):
    with Path(path).open("rb") as stream:
        raw = stream.read(32001)
    if len(raw) > 32000:
        raise ValueError("Report too large")
    return raw.decode("utf-8-sig")


def compare(before, after):
    a, b = json.loads(before), json.loads(after)
    for item in (a, b):
        if (not isinstance(item, dict) or item.get("format") != "nv-gpu-1"
                or not isinstance(item.get("cases"), dict) or item.get("backend") not in ("cuda", "opencl")
                or item.get("size") not in (1024, 2048, 4096, 8192)
                or any(not isinstance(item.get(k), str) or not item[k]
                       for k in ("gpu", "runtime", "driver", "label"))):
            raise ValueError("Invalid benchmark report")
    mismatch = [k for k in ("gpu","runtime","driver","backend","size","index") if a.get(k) != b.get(k)]
    if mismatch:
        raise ValueError("Different " + ", ".join(mismatch))
    ratios = {}
    for key in a["cases"].keys() & b["cases"].keys():
        samples = [x["cases"][key] for x in (a,b)]
        if not all(isinstance(x, dict) for x in samples):
            raise ValueError("Invalid result")
        if any("skipped" in x for x in samples):
            continue
        times = [x.get("ms") for x in samples]
        if not all(type(v) in (float,int) and 0.000001 <= v < 60000 for v in times):
            raise ValueError("Invalid timing")
        ratios[key] = round(times[0]/times[1], 4)
    if not ratios:
        raise ValueError("No common measured cases")
    return {"before": a["label"], "after": b["label"], "speedup":ratios,
            "limits":"Check device identity, driver, clocks, power and load separately. Labels do not prove boot state."}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("backend", choices=("opencl","cuda"))
    p.add_argument("label", choices=("baseline","candidate"))
    p.add_argument("--index", type=int, choices=range(32), default=0)
    p.add_argument("--size", type=int, choices=(1024,2048,4096,8192), default=2048)
    p.add_argument("--output", required=True, type=Path)
    args = p.parse_args(argv)
    if args.output.suffix.lower() != ".json" or args.output.exists():
        p.error("Choose a new .json file")
    try:
        report = (cuda if args.backend=="cuda" else opencl)(args.size, args.index)
        report.update(format="nv-gpu-1", backend=args.backend, index=args.index, label=args.label, size=args.size)
        text = json.dumps(report, allow_nan=False, indent=2)
        with args.output.open("x",encoding="utf8") as f:
            f.write(text + "\n")
        print(text)
        return 0 if any("ms" in row for row in report["cases"].values()) else 1
    except Exception as exc:
        p.error(f"{type(exc).__name__}: {exc}")


if __name__ == "__main__":
    sys.exit(main())
