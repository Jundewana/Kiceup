// "Panggung Dalang.exe": klik pertama memasang (Pasang.bat), klik berikutnya menyalakan Panggung tanpa jendela hitam,
// membukanya di jendela sendiri, dan menunggu di dekat jam. Dibangun oleh peluncur/bangun.ps1 dengan csc bawaan Windows (C# 5).
//   --tutup        menutup Panggung yang dinyalakan exe ini, tanpa bertanya
//   argumen lain   diteruskan ke `python main.py web`, mis. --port 8797
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Net;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Windows.Forms;

[assembly: AssemblyTitle("Panggung Dalang")]
[assembly: AssemblyProduct("Panggung Dalang")]
[assembly: AssemblyVersion("1.0.0.0")]

static class Peluncur {
    [DllImport("kernel32.dll")] static extern bool AttachConsole(int pid);
    [DllImport("kernel32.dll")] static extern bool FreeConsole();
    [DllImport("kernel32.dll")] static extern bool SetConsoleCtrlHandler(IntPtr h, bool abaikan);
    [DllImport("kernel32.dll")] static extern bool GenerateConsoleCtrlEvent(uint jenis, uint grup);

    const string NAMA = "Panggung Dalang";
    static readonly string akar = AppDomain.CurrentDomain.BaseDirectory;
    static readonly object kunciLog = new object();
    static string port = "8766", alamat;
    static Process server;
    static StreamWriter log;
    static volatile bool menutup;

    [STAThread]
    static int Main(string[] arg) {
        Application.EnableVisualStyles();
        var sisa = new List<string>();
        bool tutup = false;
        for (int i = 0; i < arg.Length; i++) {
            if (arg[i] == "--tutup") { tutup = true; continue; }
            if (arg[i] == "--port" && i + 1 < arg.Length) port = arg[i + 1];
            sisa.Add(arg[i]);
        }
        alamat = "http://localhost:" + port;
        string id = @"Local\PanggungDalang-" + port;
        if (tutup) {
            EventWaitHandle s;
            if (!EventWaitHandle.TryOpenExisting(id + "-tutup", out s)) return 1;
            s.Set();
            return 0;
        }
        if (!File.Exists(Path.Combine(akar, "main.py"))) {
            Pesan("Ekstrak dulu seluruh isi ZIP ke folder biasa, lalu buka " + NAMA + " dari folder itu.", MessageBoxIcon.Warning);
            return 1;
        }
        bool pertama;
        using (new Mutex(true, id, out pertama)) {
            if (Hidup()) { BukaJendela(); return 0; }              // sudah menyala, dari exe ini atau dari terminal
            if (!pertama) return 0;                                 // klik kedua saat masih memuat: yang pertama yang membuka
            BenahiPath();
            if (!Terpasang() && !Pasang()) return 1;
            using (var sinyal = new EventWaitHandle(false, EventResetMode.ManualReset, id + "-tutup")) return Jalankan(sisa, sinyal);
        }
    }

    static void Pesan(string teks, MessageBoxIcon ikon) { MessageBox.Show(teks, NAMA, MessageBoxButtons.OK, ikon); }

    static bool Terpasang() {
        return File.Exists(Path.Combine(akar, @".venv\Scripts\python.exe")) && Directory.Exists(Path.Combine(akar, @"racik\remotion\node_modules\remotion"));
    }

    static bool Pasang() {
        var j = MessageBox.Show("Perlengkapannya belum lengkap di komputer ini. Pasang sekarang?\n\nPerlu internet dan beberapa menit. Panggung terbuka sendiri sesudah selesai.",
            NAMA, MessageBoxButtons.OKCancel, MessageBoxIcon.Information);
        if (j != DialogResult.OK) return false;
        var m = new ProcessStartInfo(Path.Combine(akar, "Pasang.bat")) { WorkingDirectory = akar, UseShellExecute = false };
        m.EnvironmentVariables["JEDA"] = "gagal";                   // jendelanya hanya menunggu dibaca bila gagal
        using (var p = Process.Start(m)) p.WaitForExit();
        BenahiPath();
        if (Terpasang()) return true;
        Pesan("Pemasangannya belum selesai. Buka " + NAMA + " sekali lagi untuk melanjutkan.", MessageBoxIcon.Warning);
        return false;
    }

    // Program yang baru dipasang winget belum ada di PATH milik proses ini.
    static void BenahiPath() {
        var b = new List<string> { Environment.GetEnvironmentVariable("PATH"),
            Environment.GetEnvironmentVariable("PATH", EnvironmentVariableTarget.Machine), Environment.GetEnvironmentVariable("PATH", EnvironmentVariableTarget.User),
            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), @"Microsoft\WinGet\Links"),
            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), @".local\bin") };
        var urut = new List<string>();
        foreach (var x in string.Join(";", b.ToArray()).Split(new[] { ';' }, StringSplitOptions.RemoveEmptyEntries))
            if (!urut.Exists(y => string.Equals(x, y, StringComparison.OrdinalIgnoreCase))) urut.Add(x);
        Environment.SetEnvironmentVariable("PATH", string.Join(";", urut.ToArray()));
    }

    static bool Hidup() {
        try {
            var r = (HttpWebRequest)WebRequest.Create("http://127.0.0.1:" + port + "/api/info");   // bukan localhost: .NET mencoba ::1 dulu dan menunggu 2 detik
            r.Timeout = 1500; r.Proxy = null;
            using (var j = r.GetResponse()) using (var b = new StreamReader(j.GetResponseStream())) return b.ReadToEnd().Contains("\"mode\"");
        } catch (Exception) { return false; }
    }

    // Jendela sendiri tanpa tab: Brave, Edge, atau Chrome. Tidak ada ketiganya: peramban bawaan.
    static void BukaJendela() {
        foreach (var rel in new[] { @"BraveSoftware\Brave-Browser\Application\brave.exe", @"Microsoft\Edge\Application\msedge.exe", @"Google\Chrome\Application\chrome.exe" })
            foreach (var v in new[] { "ProgramW6432", "ProgramFiles(x86)", "LOCALAPPDATA" }) {
                var d = Environment.GetEnvironmentVariable(v);
                if (string.IsNullOrEmpty(d) || !File.Exists(Path.Combine(d, rel))) continue;
                try { Process.Start(new ProcessStartInfo(Path.Combine(d, rel), "--app=" + alamat) { UseShellExecute = false }); return; }
                catch (Exception) { }
            }
        Process.Start(alamat);
    }

    static string Kutip(List<string> a) {
        var s = new StringBuilder("main.py web --tanpa-browser");
        foreach (var x in a) s.Append(" \"").Append(x.Replace("\"", "")).Append('"');
        return s.ToString();
    }

    static void Catat(object o, DataReceivedEventArgs e) {
        if (e.Data != null) lock (kunciLog) { try { log.WriteLine(e.Data); } catch (ObjectDisposedException) { } }
    }

    static int Jalankan(List<string> sisa, EventWaitHandle sinyal) {
        string berkasLog = Path.Combine(akar, @"data\logs\panggung-" + port + ".log");
        Directory.CreateDirectory(Path.GetDirectoryName(berkasLog));
        log = new StreamWriter(new FileStream(berkasLog, FileMode.Create, FileAccess.Write, FileShare.ReadWrite), new UTF8Encoding(false)) { AutoFlush = true };
        var m = new ProcessStartInfo(Path.Combine(akar, @".venv\Scripts\python.exe"), Kutip(sisa)) {
            WorkingDirectory = akar, UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true, RedirectStandardError = true,
            StandardOutputEncoding = Encoding.UTF8, StandardErrorEncoding = Encoding.UTF8 };
        m.EnvironmentVariables["PYTHONUTF8"] = "1";
        m.EnvironmentVariables["PYTHONUNBUFFERED"] = "1";
        server = Process.Start(m);
        server.OutputDataReceived += Catat; server.ErrorDataReceived += Catat;
        server.BeginOutputReadLine(); server.BeginErrorReadLine();

        var ikon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        var muat = LayarMuat(ikon);
        muat.Show();
        var menu = new ContextMenuStrip();
        var baki = new NotifyIcon { Icon = ikon, Text = NAMA, ContextMenuStrip = menu, Visible = true };
        menu.Items.Add("Buka Panggung", null, (o, e) => BukaJendela());
        menu.Items.Add("Keluar", null, (o, e) => {
            var j = MessageBox.Show("Matikan Panggung?\n\nKonten terjadwal tidak terkirim selama Panggung mati.", NAMA, MessageBoxButtons.YesNo, MessageBoxIcon.Question, MessageBoxDefaultButton.Button2);
            if (j == DialogResult.Yes) Application.ExitThread();
        });
        baki.MouseClick += (o, e) => { if (e.Button == MouseButtons.Left) BukaJendela(); };

        bool siap = false; int kode = 0, sedang = 0;
        var mulai = DateTime.UtcNow;
        var detak = new System.Windows.Forms.Timer { Interval = 400 };
        bool hidup = false;
        detak.Tick += (o, e) => {
            if (sinyal.WaitOne(0)) { Application.ExitThread(); return; }
            if (server.HasExited) {
                detak.Stop(); muat.Hide(); kode = 1;
                Pesan("Panggung berhenti. Buka lagi " + NAMA + ". Bila berulang, kirim berkas ini ke yang membantu Anda:\n\n" + berkasLog, MessageBoxIcon.Error);
                Application.ExitThread(); return;
            }
            if (siap) return;
            if (hidup) {
                siap = true; muat.Hide(); BukaJendela();
                baki.ShowBalloonTip(6000, "Panggung menyala", "Jendelanya boleh ditutup. Biarkan logo ini di dekat jam supaya konten terjadwal terkirim.", ToolTipIcon.None);
                return;
            }
            if ((DateTime.UtcNow - mulai).TotalSeconds > 90) {
                detak.Stop(); muat.Hide(); kode = 1;
                Pesan("Panggung belum menjawab sesudah 90 detik. Catatannya ada di:\n\n" + berkasLog, MessageBoxIcon.Error);
                Application.ExitThread(); return;
            }
            if (Interlocked.Exchange(ref sedang, 1) == 0)          // ditanyakan di belakang supaya layar muat tidak membeku
                ThreadPool.QueueUserWorkItem(_ => { hidup = Hidup(); Interlocked.Exchange(ref sedang, 0); });
        };
        detak.Start();
        Application.Run();
        baki.Visible = false; baki.Dispose();
        Matikan();
        return kode;
    }

    // Ctrl+C ke konsol tersembunyi milik server: Panggung dan bot berhenti baik-baik, pekerja video (konsolnya sendiri) tetap selesai.
    static void Matikan() {
        if (menutup || server == null || server.HasExited) return;
        menutup = true;
        if (AttachConsole(server.Id)) {
            SetConsoleCtrlHandler(IntPtr.Zero, true);
            GenerateConsoleCtrlEvent(0, 0);
            server.WaitForExit(15000);
            FreeConsole();
        }
        if (!server.HasExited) { try { server.Kill(); } catch (Exception) { } }
    }

    static Form LayarMuat(Icon ikon) {
        var f = new Form { FormBorderStyle = FormBorderStyle.None, StartPosition = FormStartPosition.CenterScreen, ClientSize = new Size(320, 96), Text = NAMA,
            Icon = ikon, BackColor = Color.FromArgb(22, 25, 28), ForeColor = Color.FromArgb(238, 240, 242), ShowInTaskbar = true };
        f.Controls.Add(new PictureBox { Image = new Icon(ikon, 48, 48).ToBitmap(), SizeMode = PictureBoxSizeMode.StretchImage, Bounds = new Rectangle(24, 24, 48, 48) });
        f.Controls.Add(new Label { Text = "Membuka Panggung...", Font = new Font("Segoe UI", 11f), AutoSize = false, TextAlign = ContentAlignment.MiddleLeft, Bounds = new Rectangle(88, 24, 216, 48) });
        return f;
    }
}
