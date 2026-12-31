using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Text;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

partial class Pilot : Form
{
    const string Page = "https://pilot.local/index.html";
    readonly string root = AppDomain.CurrentDomain.BaseDirectory;
    readonly string store = Path.Combine(Environment.GetEnvironmentVariable("LOCALAPPDATA"), "AssemblyPilot-AI-0.6");
    readonly JavaScriptSerializer json = new JavaScriptSerializer();
    readonly WebView2 view = new WebView2();
    Process worker;
    bool closing;

    [System.Runtime.InteropServices.DllImport("user32.dll")]
    static extern bool SetProcessDPIAware();

    [STAThread]
    static void Main()
    {
#if UI_CHECK
        using (var mutex = new System.Threading.Mutex(false, @"Local\AssemblyPilot-UI-check"))
#else
        using (var mutex = new System.Threading.Mutex(false, @"Local\AssemblyPilot-Desktop-AI-06"))
#endif
        {
            if (!mutex.WaitOne(0)) {
                MessageBox.Show("工作台已经打开，请切回 AssemblyPilot。", "AssemblyPilot");
                return;
            }
            SetProcessDPIAware();
            Application.EnableVisualStyles();
            Application.Run(new Pilot());
        }
    }

    Pilot()
    {
        Text = "AssemblyPilot   ·   智能整机装配与制造助手";
        Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        StartPosition = FormStartPosition.CenterScreen;
        MinimumSize = new Size(880, 600);
        Size = new Size(1520, 960);
        WindowState = FormWindowState.Maximized;
#if UI_CHECK
        WindowState = FormWindowState.Normal;
        ClientSize = new Size(1240, 732);
        Opacity = 0;
        ShowInTaskbar = false;
#endif
        view.Dock = DockStyle.Fill;
        Controls.Add(view);
        Shown += Start;
        FormClosing += delegate {
            closing = true;
            if (worker != null && !worker.HasExited) worker.StandardInput.Close();
        };
    }

    async void Start(object sender, EventArgs args)
    {
        try {
            Directory.CreateDirectory(store);
            var environment = await CoreWebView2Environment.CreateAsync(null, Path.Combine(store,"WebView"));
            await view.EnsureCoreWebView2Async(environment);
            var core = view.CoreWebView2;
            core.SetVirtualHostNameToFolderMapping("pilot.local", Path.Combine(root,"ui"), CoreWebView2HostResourceAccessKind.Deny);
            core.Settings.AreDevToolsEnabled = false;
            core.Settings.AreDefaultContextMenusEnabled = false;
            core.Settings.IsStatusBarEnabled = false;
            core.Settings.AreHostObjectsAllowed = false;
            core.Settings.IsPasswordAutosaveEnabled = false;
            core.Settings.IsGeneralAutofillEnabled = false;
            core.NavigationStarting += (source, nav) => { nav.Cancel = nav.Uri != Page; };
            core.NewWindowRequested += (source, window) => { window.Handled = true; };
            core.WebMessageReceived += Receive;
#if UI_CHECK && !TOUR
            await core.AddScriptToExecuteOnDocumentCreatedAsync("HTMLCanvasElement.prototype.getContext=function(){return null}");
#endif
            core.Navigate(Page);
#if UI_CHECK
            await CheckUI();
#endif
        } catch (Exception error) {
#if UI_CHECK
            File.WriteAllText(Path.Combine(store,"failure.txt"), error.ToString());
            Environment.ExitCode = 1;
#else
            MessageBox.Show("工作台启动失败，请检查 Microsoft Edge WebView2 运行环境。\n"+error.Message, Text);
#endif
            Close();
        }
    }

    void Notify(string kind, string text)
    {
        view.CoreWebView2.PostWebMessageAsJson(json.Serialize(new {kind, text}));
    }

    void StartWorker()
    {
        var startup = new ProcessStartInfo(Path.Combine(root,"runtime","python.exe"), "-B -X utf8 -u engine/worker.py");
        startup.WorkingDirectory = root;
        startup.UseShellExecute = false;
        startup.CreateNoWindow = true;
        startup.EnvironmentVariables["OPENBLAS_NUM_THREADS"] = "1";
        startup.EnvironmentVariables["OMP_NUM_THREADS"] = "1";
        startup.EnvironmentVariables["MKL_NUM_THREADS"] = "1";
        startup.EnvironmentVariables["NUMEXPR_NUM_THREADS"] = "1";
        startup.RedirectStandardInput = true;
        startup.RedirectStandardOutput = true;
        startup.RedirectStandardError = true;
        startup.StandardOutputEncoding = Encoding.UTF8;
        startup.StandardErrorEncoding = Encoding.UTF8;
        var process = new Process { StartInfo = startup, EnableRaisingEvents = true };
        worker = process;
        process.OutputDataReceived += (sender, line) => {
            if (line.Data == null || closing) return;
            BeginInvoke((Action)delegate {
                if (closing || worker != process) return;
                if (line.Data.StartsWith("{")) view.CoreWebView2.PostWebMessageAsJson(line.Data);
            });
        };
        process.ErrorDataReceived += (sender, line) => {
            if (line.Data == null) return;
            try { File.AppendAllText(Path.Combine(store,"engine.log"), line.Data+"\n"); } catch (IOException) {}
        };
        process.Exited += delegate {
            if (!closing) BeginInvoke((Action)delegate {
                if (!closing && worker == process) Notify("offline", "本地分析进程已退出，请重新打开工程");
            });
        };
        process.Start();
        process.BeginOutputReadLine();
        process.BeginErrorReadLine();
    }

    void Receive(object sender, CoreWebView2WebMessageReceivedEventArgs args)
    {
        if (args.Source != Page || closing) return;
        try {
            var request = json.Deserialize<Dictionary<string, object>>(args.WebMessageAsJson);
            var action = (string)request["action"];
            var filters = new Dictionary<string,string> {
                {"aiReplace", "位号 STEP 模型|*.step;*.stp"},
                {"pick", "嘉立创 EDA 工程|*.eprj3"}, {"model", "STEP 三维模型|*.step;*.stp"},
                {"bom", "物料表|*.xlsx;*.csv"}, {"capture", "嘉立创 EDA 客户端|lceda-pro.exe"}
            };
            if (action.StartsWith("curve")) {
#if CONTOUR_TEST
                ChooseTestFile(request, action);
#else
                if (action=="curveOpen" || action=="curveDevices" || action=="curveParts" || action=="curveReplace") {
                    using (var picker = new OpenFileDialog { RestoreDirectory=true, Multiselect=action=="curveParts",
                        Filter=action=="curveOpen" ? "装配工程或 EDA 单板|*.apilot;*.eprj3" : "同基准 STEP|*.step;*.stp" }) {
                        if (picker.ShowDialog(this)!=DialogResult.OK) { Notify("curveDone",""); return; }
                        if (picker.Multiselect) request["paths"]=picker.FileNames;
                        else request["path"]=picker.FileName;
                    }
                } else if (action=="curveSave" || action=="curveExport") {
                    using (var picker = new SaveFileDialog { RestoreDirectory=true,
                        Filter=action=="curveSave" ? "可编辑工程|*.apilot" : "静态评审包|*.zip" }) {
                        if (picker.ShowDialog(this)!=DialogResult.OK) { Notify("curveDone",""); return; }
                        request["path"]=picker.FileName;
                    }
                }
#endif
            } else if (action == "aiImportParts") {
                if (request.ContainsKey("drop")) {
                    var paths = new List<string>();
                    foreach (var item in args.AdditionalObjects) {
                        var file = item as CoreWebView2File;
                        if (file == null || paths.Count >= 24) throw new ArgumentException("请拖入最多 24 个零件文件");
                        paths.Add(file.Path);
                    }
                    request["paths"] = paths.ToArray();
                } else {
#if UI_CHECK && !TOUR
                var samples = Path.GetFullPath(Path.Combine(root,@"..\..\AssemblyPilot-R03\stage0\STEP"));
                request["paths"] = request.ContainsKey("id") ? new [] { Path.Combine(samples,"08a_key.step") } :
                    new [] { Path.Combine(samples,"08a_key.step"), Path.Combine(samples,"08b_knob.step") };
#else
                using (var picker = new OpenFileDialog { Filter="机械零件|*.step;*.stp;*.stl", Multiselect=!request.ContainsKey("id"), RestoreDirectory=true }) {
                    if (picker.ShowDialog(this) != DialogResult.OK) { Notify("aiDone",""); return; }
                    request["paths"] = picker.FileNames;
                }
#endif
                }
            } else if (action == "aiApply" || action == "aiSkillImport") {
                if (action == "aiApply") {
                    if ((bool)request["client"]) {
                        using (var picker = new OpenFileDialog { Filter=filters["capture"], RestoreDirectory=true }) {
                            if (picker.ShowDialog(this) != DialogResult.OK) { Notify("aiDone",""); return; }
                            request["clientPath"] = picker.FileName;
                        }
                    }
                }
                using (var picker = new FolderBrowserDialog { Description=action=="aiApply"?"选择原工程之外的保存位置，将新建评审副本目录":"选择含 SKILL.md 的技能目录" }) {
                    if (picker.ShowDialog(this) != DialogResult.OK) { Notify("aiDone",""); return; }
                    request["path"] = action=="aiApply" ? Path.Combine(picker.SelectedPath,"PCB-"+DateTime.Now.ToString("yyyyMMdd-HHmmss-fff")) : picker.SelectedPath;
                }
            } else if (filters.ContainsKey(action)) {
                using (var picker = new OpenFileDialog { Filter=filters[action], RestoreDirectory=true }) {
                    if (picker.ShowDialog(this) != DialogResult.OK) { if(action=="aiReplace") Notify("aiDone",""); return; }
                    request["path"] = picker.FileName;
                    if (action == "pick") request["action"] = "open";
                }
            } else if (action == "folder") {
                using (var picker = new FolderBrowserDialog { Description="选择工程根目录或板卡工程目录", ShowNewFolderButton=false }) {
                    if (picker.ShowDialog(this) != DialogResult.OK) return;
                    request["path"] = picker.SelectedPath;
                    request["action"] = "open";
                }
            } else if (action == "export" || action == "aiExport") {
                using (var picker = new SaveFileDialog { Filter="AssemblyPilot 资料包|*.zip", RestoreDirectory=true }) {
                    var name = (string)request["name"];
                    var kind = request.ContainsKey("kind") ? (string)request["kind"] : "review";
                    var label = kind == "review" ? "仅供评审" : kind == "reference" ? "结构参考-仅供评审" :
                                kind == "checklist" ? "五类清单-仅供评审" : kind == "all" ? "整机制造" : kind+"-分项制造";
                    name += "-"+label;
                    foreach (var item in Path.GetInvalidFileNameChars()) name = name.Replace(item, '_');
                    picker.FileName = name+"-"+DateTime.Now.ToString("yyyyMMdd-HHmmss")+".zip";
                    if (picker.ShowDialog(this) != DialogResult.OK) { if(action=="aiExport") Notify("aiDone",""); return; }
                    request["path"] = picker.FileName;
                }
            }
            if (worker == null || worker.HasExited) StartWorker();
            var bytes = Encoding.UTF8.GetBytes(json.Serialize(request)+"\n");
            worker.StandardInput.BaseStream.Write(bytes, 0, bytes.Length);
            worker.StandardInput.BaseStream.Flush();
        } catch (Exception error) {
            Notify("error", error.Message);
            Notify("aiDone","");
        }
    }
}
