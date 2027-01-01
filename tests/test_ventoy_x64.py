import pathlib, unittest
B = (pathlib.Path(__file__).resolve().parents[1] / "src")
S = (B / 'Create-USB.ps1').read_text(encoding='utf-8')

class T(unittest.TestCase):
    def test_x64_copied_from_altexe_to_main(self):
        # Root cause Exit 1 / no cli_log: X64 must not run from altexe.
        self.assertIn(r"altexe\Ventoy2Disk_X64.exe", S)
        self.assertIn("Copy-Item $x64src $x64dst -Force", S)
        self.assertIn(r"Where-Object{$_.DirectoryName -notmatch '\\altexe$'}", S)

    def test_workingdir_is_main_dir(self):
        self.assertIn("$ventoyDir=$mainExe.DirectoryName", S)
        self.assertIn("-WorkingDirectory $ventoyDir", S)
        self.assertNotIn("-WorkingDirectory $exe.DirectoryName", S)

    def test_args_array(self):
        self.assertIn("$vargs=@('VTOYCLI','/I'", S)
        self.assertIn('"/PhyDrive:$($disk.Number)"', S)
        self.assertIn('"/R:$reserveMB"', S)
        self.assertIn("-ArgumentList $vargs", S)

    def test_log_in_main_dir_and_search(self):
        self.assertIn("$log=Join-Path $ventoyDir 'cli_log.txt'", S)
        self.assertNotIn("Join-Path $exe.DirectoryName 'cli_log.txt'", S)
        self.assertIn("cli_done.txt", S)
        self.assertIn("cli_percent.txt", S)

    def test_no_retry_after_failed_install(self):
        self.assertIn("$exe=$mainExe", S)
        self.assertIn("No automatic retry", S)

    def test_no_transcript_outfile_collision(self):
        self.assertNotIn("Out-File $logFile -Append", S)

if __name__ == '__main__':
    unittest.main()
