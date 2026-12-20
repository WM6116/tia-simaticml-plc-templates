using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using System.Text;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Siemens.Engineering;
using Siemens.Engineering.HW;
using Siemens.Engineering.HW.Features;
using Siemens.Engineering.Hmi;
using Siemens.Engineering.Hmi.Screen;
using Siemens.Engineering.SW;
using Siemens.Engineering.SW.Blocks;
using Siemens.Engineering.SW.ExternalSources;
using Siemens.Engineering.SW.Tags;
using Siemens.Engineering.Compiler;
using Siemens.Engineering.Connection;
using Siemens.Engineering.Download;

class Tia
{
    static readonly string ROOT = ResolveTiaRoot();
    static TiaPortal _portal;
    static Project _proj;
    static string _path = "";
    static bool _attached = false;
    static int _attachedPid = 0;

    static string ResolveTiaRoot()
    {
        string env = Environment.GetEnvironmentVariable("TIA_PORTAL_ROOT");
        if (!string.IsNullOrEmpty(env) && Directory.Exists(env)) return env;
        string[] defaults = {
            @"C:\Program Files\Siemens\Automation\Portal V15",
            @"C:\Program Files\Siemens\Automation\Portal V15_1",
            @"C:\Program Files\Siemens\Automation\Portal V16",
            @"C:\Program Files\Siemens\Automation\Portal V17",
            @"C:\Program Files\Siemens\Automation\Portal V18",
            @"C:\Program Files\Siemens\Automation\Portal V19"
        };
        foreach (string p in defaults) { if (Directory.Exists(p)) return p; }
        return defaults[0];
    }

    static Assembly Resolve(object s, ResolveEventArgs e)
    {
        string n = new AssemblyName(e.Name).Name;
        string[] dirs = { Path.Combine(ROOT, "bin"), Path.Combine(ROOT, "PublicAPI", "V15"), Path.Combine(ROOT, "bin", "PublicAPI") };
        foreach (string d in dirs)
        {
            string p = Path.Combine(d, n + ".dll");
            if (File.Exists(p)) { try { return Assembly.LoadFrom(p); } catch { } }
        }
        return null;
    }

    static int Main(string[] args)
    {
        AppDomain.CurrentDomain.AssemblyResolve += new ResolveEventHandler(Resolve);
        try { return Run(args); }
        catch (Exception e)
        {
            Exception x = e; while (x.InnerException != null) x = x.InnerException;
            W("{\"ok\":false,\"err\":\"" + Esc(x.GetType().Name) + "\",\"msg\":\"" + Esc(x.Message) + "\"}");
            return 2;
        }
    }

    [MethodImpl(MethodImplOptions.NoInlining)]
    static int Run(string[] a)
    {
        if (a.Length == 0 || a[0].ToLower() == "help") { W(Help()); return 0; }

        List<string> specs = new List<string>();
        if (a[0].ToLower() == "batchfile" && a.Length > 1)
        {
            foreach (string line in File.ReadAllLines(a[1]))
            {
                string s = line.Trim();
                if (s.Length > 0 && !s.StartsWith("#")) specs.Add(s);
            }
        }
        else if (a[0].ToLower() == "batch")
        {
            for (int i = 1; i < a.Length; i++) specs.Add(a[i]);
        }
        else
        {
            StringBuilder sb = new StringBuilder();
            for (int i = 0; i < a.Length; i++) { if (i > 0) sb.Append("|"); sb.Append(a[i]); }
            specs.Add(sb.ToString());
        }

        StringBuilder outBuf = new StringBuilder("{\"ok\":true,\"n\":" + specs.Count + ",\"r\":[");
        int failed = 0;
        for (int i = 0; i < specs.Count; i++)
        {
            string r;
            try { r = Exec(specs[i].Split('|')); }
            catch (Exception e)
            {
                Exception x = e; while (x.InnerException != null) x = x.InnerException;
                r = "{\"ok\":false,\"err\":\"" + Esc(x.GetType().Name) + "\",\"msg\":\"" + Esc(x.Message) + "\"}";
            }
            if (r.StartsWith("{\"ok\":false")) failed++;
            if (i > 0) outBuf.Append(",");
            outBuf.Append(r);
        }
        outBuf.Append("],\"failed\":" + failed + "}");
        W(outBuf.ToString());
        try { Detach(); } catch { }
        return 0;
    }

    static string Exec(string[] f)
    {
        string verb = f[0].ToLower();
        if (verb == "doctor") return Doctor();
        if (verb == "close") { Detach(); return "{\"ok\":true,\"detached\":true}"; }

        string path = f.Length > 1 ? f[1].Trim('"') : "";
        if (path.Length == 0) return "{\"ok\":false,\"err\":\"need_path\"}";

        if (verb == "new")
        {
            EnsurePortal(null);
            string nm = Path.GetFileNameWithoutExtension(path);
            string dir = Path.GetDirectoryName(path);
            if (dir.Length > 0 && !Directory.Exists(dir)) Directory.CreateDirectory(dir);
            if (_attached) Detach(); else CloseProj();
            _proj = _portal.Projects.Create(new DirectoryInfo(dir), nm);
            _path = _proj.Path.FullName;
            return "{\"ok\":true,\"created\":\"" + Esc(_path) + "\"}";
        }

        string real = ResolveProj(path);
        if (real == null) return "{\"ok\":false,\"err\":\"no_project\",\"msg\":\"" + Esc(path) + "\"}";
        EnsurePortal(real);
        EnsureProj(real);

        string dev = f.Length > 2 ? f[2].Trim('"') : "";

        if (verb == "attach")
            return "{\"ok\":true,\"mode\":\"" + (_attached ? "attached" : "launched") + "\",\"pid\":" + _attachedPid + ",\"project\":\"" + Esc(_proj.Name) + "\"}";

        if (verb == "compileall") return CompileAll();

        if (verb == "save")
        {
            _proj.Save();
            return "{\"ok\":true,\"saved\":\"" + Esc(real) + "\",\"devices\":" + _proj.Devices.Count + "}";
        }

        if (verb == "devs") return Devs();

        if (verb == "addhmi")
        {
            string ord = f.Length > 2 ? f[2].Trim('"') : "";
            string nm = f.Length > 3 ? f[3].Trim('"') : "HMI_1";
            if (ord.Length == 0) return "{\"ok\":false,\"err\":\"need_order_number\"}";
            if (!ord.StartsWith("OrderNumber:") && !ord.StartsWith("System:")) ord = "OrderNumber:" + ord;
            string e1 = null, e2 = null;
            try
            {
                Device nd = _proj.Devices.CreateWithItem(ord, nm, null);
                return "{\"ok\":true,\"via\":\"createWithItem\",\"added\":\"" + Esc(nd.Name) + "\",\"type\":\"" + Esc(nd.TypeIdentifier) + "\",\"items\":" + nd.DeviceItems.Count + "}";
            }
            catch (Exception ex) { e1 = Short(ex); }
            try
            {
                Device nd = _proj.Devices.Create(ord, nm);
                return "{\"ok\":true,\"via\":\"create\",\"added\":\"" + Esc(nd.Name) + "\",\"type\":\"" + Esc(nd.TypeIdentifier) + "\",\"items\":" + nd.DeviceItems.Count + "}";
            }
            catch (Exception ex) { e2 = Short(ex); }
            return "{\"ok\":false,\"err\":\"add_failed\",\"createWithItem\":\"" + Esc(e1) + "\",\"create\":\"" + Esc(e2) + "\"}";
        }

        if (verb == "list")
        {
            StringBuilder sb = new StringBuilder("{\"ok\":true,\"project\":\"" + Esc(_proj.Name) + "\",\"count\":" + _proj.Devices.Count + ",\"devices\":[");
            int i = 0;
            foreach (Device d in _proj.Devices)
            {
                if (i++ > 0) sb.Append(",");
                sb.Append("{\"n\":\"" + Esc(d.Name) + "\",\"type\":\"" + Esc(d.TypeIdentifier) + "\"}");
            }
            sb.Append("]}");
            return sb.ToString();
        }

        Device devObj = FindDevice(_proj, dev);
        if (devObj == null) return "{\"ok\":false,\"err\":\"no_device\",\"msg\":\"" + Esc(dev) + "\"}";

        // ---- HMI verbs: no PlcSoftware required ----
        if (verb == "hscreens" || verb == "hexp" || verb == "himp")
        {
            HmiTarget hmi = GetHmi(devObj);
            if (hmi == null) return "{\"ok\":false,\"err\":\"no_hmi\",\"device\":\"" + Esc(devObj.Name) + "\",\"type\":\"" + Esc(devObj.TypeIdentifier) + "\"}";

            if (verb == "hscreens")
            {
                List<Screen> scs = new List<Screen>();
                WalkHmi(hmi.ScreenFolder, scs, 0);
                StringBuilder sb = new StringBuilder("{\"ok\":true,\"hmi\":\"" + Esc(hmi.Name) + "\",\"count\":" + scs.Count + ",\"screens\":[");
                for (int i = 0; i < scs.Count; i++) { if (i > 0) sb.Append(","); sb.Append("\"" + Esc(scs[i].Name) + "\""); }
                sb.Append("]}");
                return sb.ToString();
            }

            if (verb == "hexp")
            {
                string outDir = f.Length > 3 ? f[3].Trim('"') : Path.Combine(Path.GetTempPath(), "tia_hexp");
                if (!Directory.Exists(outDir)) Directory.CreateDirectory(outDir);
                List<Screen> scs = new List<Screen>();
                WalkHmi(hmi.ScreenFolder, scs, 0);
                int ok = 0, bad = 0; string err1 = null; long bytes = 0;
                foreach (Screen s in scs)
                {
                    string fp = Path.Combine(outDir, Safe(s.Name) + ".xml");
                    try
                    {
                        if (File.Exists(fp)) File.Delete(fp);
                        s.Export(new FileInfo(fp), ExportOptions.None); ok++;
                        try { bytes += new FileInfo(fp).Length; } catch { }
                    }
                    catch (Exception ex) { bad++; if (err1 == null) err1 = ex.GetType().Name + ": " + ex.Message; }
                }
                return "{\"ok\":true,\"hmi\":\"" + Esc(hmi.Name) + "\",\"exported\":" + ok + ",\"failed\":" + bad + ",\"bytes\":" + bytes + ",\"dir\":\"" + Esc(outDir) + "\",\"err1\":\"" + Esc(err1) + "\"}";
            }

            // himp
            string file = f.Length > 3 ? f[3].Trim('"') : "";
            if (!File.Exists(file)) return "{\"ok\":false,\"err\":\"no_file\",\"msg\":\"" + Esc(file) + "\"}";
            IList<Screen> got = hmi.ScreenFolder.Screens.Import(new FileInfo(file), ImportOptions.Override);
            StringBuilder rb = new StringBuilder("{\"ok\":true,\"imported\":" + got.Count + ",\"names\":[");
            for (int i = 0; i < got.Count; i++) { if (i > 0) rb.Append(","); rb.Append("\"" + Esc(got[i].Name) + "\""); }
            rb.Append("]}");
            return rb.ToString();
        }

        // hconn|工程|HMI_1  —— 反射查看 HMI 连接组合（名称 + Create 签名）
        if (verb == "hconn")
        {
            HmiTarget hmi2 = GetHmi(devObj);
            if (hmi2 == null) return "{\"ok\":false,\"err\":\"no_hmi\"}";
            object comp = hmi2.Connections;
            Type ct = comp.GetType();
            List<string> nmx = new List<string>();
            int cnt2 = 0;
            IEnumerable en2 = comp as IEnumerable;
            if (en2 != null) foreach (object o in en2) { cnt2++; nmx.Add(Str(Prop(o, "Name"))); }
            StringBuilder sb2 = new StringBuilder("{\"ok\":true,\"type\":\"" + Esc(ct.FullName) + "\",\"count\":" + cnt2 + ",\"names\":[\"" + Join(nmx) + "\"],\"methods\":[");
            int kk = 0;
            foreach (MethodInfo mi in ct.GetMethods(BindingFlags.Public | BindingFlags.Instance | BindingFlags.DeclaredOnly))
            {
                if (mi.Name.StartsWith("get_") || mi.Name.StartsWith("set_")) continue;
                if (mi.Name == "Equals" || mi.Name == "GetHashCode" || mi.Name == "ToString" || mi.Name == "GetType") continue;
                StringBuilder p1 = new StringBuilder();
                foreach (ParameterInfo pi in mi.GetParameters())
                {
                    if (p1.Length > 0) p1.Append(",");
                    p1.Append(pi.ParameterType.Name);
                }
                if (kk++ > 0) sb2.Append(",");
                sb2.Append("\"" + Esc(mi.Name + "(" + p1.ToString() + ")") + "\"");
            }
            sb2.Append("]}");
            return sb2.ToString();
        }

        // hattr|proj|HMI_1[|TagName]  -> dump every tag attribute via GetAttributeInfos
        if (verb == "hattr")
        {
            HmiTarget ha = GetHmi(devObj);
            if (ha == null) return "{\"ok\":false,\"err\":\"no_hmi\"}";
            string tn = f.Length > 3 ? f[3].Trim('"') : "";
            StringBuilder sb = new StringBuilder("{\"ok\":true,\"list\":[");
            int i3 = 0;
            IEnumerable tts = AsList(Prop(ha.TagFolder, "TagTables"));
            if (tts != null) foreach (object ttab in tts)
            {
                IEnumerable tgs = AsList(Prop(ttab, "Tags"));
                if (tgs == null) continue;
                foreach (object tg in tgs)
                {
                    string name = Str(Prop(tg, "Name"));
                    if (tn != "" && name != tn) continue;
                    if (i3++ > 0) sb.Append(",");
                    sb.Append("{\"tag\":\"" + Esc(name) + "\",\"a\":{");
                    int j3 = 0;
                    object infos = null;
                    try { MethodInfo m3 = tg.GetType().GetMethod("GetAttributeInfos"); if (m3 != null) infos = m3.Invoke(tg, null); } catch { }
                    IEnumerable ie3 = infos as IEnumerable;
                    if (ie3 != null) foreach (object ai in ie3)
                    {
                        string an = Str(Prop(ai, "Name"));
                        object vv = null;
                        try { MethodInfo m4 = tg.GetType().GetMethod("GetAttribute", new Type[] { typeof(string) }); if (m4 != null) vv = m4.Invoke(tg, new object[] { an }); } catch { }
                        if (j3++ > 0) sb.Append(",");
                        sb.Append("\"" + Esc(an) + "\":\"" + Esc(Str(vv)) + "\"");
                    }
                    sb.Append("}}");
                }
            }
            sb.Append("]}");
            return sb.ToString();
        }

        // hset|proj|HMI_1|TagName|AttrName|Value
        if (verb == "hset")
        {
            HmiTarget hs = GetHmi(devObj);
            if (hs == null) return "{\"ok\":false,\"err\":\"no_hmi\"}";
            if (f.Length < 6) return "{\"ok\":false,\"err\":\"args\"}";
            string tn2 = f[3].Trim('"'), an2 = f[4].Trim('"'), vv2 = f[5].Trim('"');
            IEnumerable tts2 = AsList(Prop(hs.TagFolder, "TagTables"));
            if (tts2 != null) foreach (object ttab in tts2)
            {
                IEnumerable tgs2 = AsList(Prop(ttab, "Tags"));
                if (tgs2 == null) continue;
                foreach (object tg in tgs2)
                {
                    if (Str(Prop(tg, "Name")) != tn2) continue;
                    try
                    {
                        MethodInfo m5 = tg.GetType().GetMethod("SetAttribute", new Type[] { typeof(string), typeof(object) });
                        m5.Invoke(tg, new object[] { an2, vv2 });
                        return "{\"ok\":true,\"set\":\"" + Esc(tn2) + "." + Esc(an2) + "=" + Esc(vv2) + "\"}";
                    }
                    catch (Exception e5)
                    {
                        Exception x5 = e5; while (x5.InnerException != null) x5 = x5.InnerException;
                        return "{\"ok\":false,\"err\":\"set_failed\",\"msg\":\"" + Esc(x5.Message) + "\"}";
                    }
                }
            }
            return "{\"ok\":false,\"err\":\"tag_not_found\"}";
        }

        // hscan|proj|HMI_1  -> dump HMI tag/connection structures
        if (verb == "hscan")
        {
            HmiTarget h9 = GetHmi(devObj);
            if (h9 == null) return "{\"ok\":false,\"err\":\"no_hmi\"}";
            StringBuilder sb9 = new StringBuilder("{\"ok\":true,\"props\":[");
            int k9 = 0;
            foreach (PropertyInfo pi in h9.GetType().GetProperties(BindingFlags.Public | BindingFlags.Instance))
            {
                if (pi.GetIndexParameters().Length > 0) continue;
                object v9 = null; string e9 = "";
                try { v9 = pi.GetValue(h9, null); } catch (Exception ex9) { e9 = ex9.GetType().Name; }
                if (k9++ > 0) sb9.Append(",");
                sb9.Append("{\"n\":\"" + Esc(pi.Name) + "\",\"t\":\"" + Esc(pi.PropertyType.Name) + "\"");
                if (e9 != "") sb9.Append(",\"err\":\"" + Esc(e9) + "\"");
                if (v9 != null)
                {
                    IEnumerable ie9 = v9 as IEnumerable;
                    int c9 = 0; List<string> n9 = new List<string>();
                    if (ie9 != null) { foreach (object o9 in ie9) { c9++; if (c9 <= 10) n9.Add(Str(Prop(o9, "Name"))); } }
                    sb9.Append(",\"it\":" + (ie9 != null ? "true" : "false") + ",\"cnt\":" + c9);
                    if (n9.Count > 0) sb9.Append(",\"names\":[\"" + Join(n9) + "\"]");
                }
                sb9.Append("}");
            }
            sb9.Append("],\"dumps\":[");
            int k10 = 0;
            foreach (PropertyInfo pi in h9.GetType().GetProperties(BindingFlags.Public | BindingFlags.Instance))
            {
                if (pi.GetIndexParameters().Length > 0) continue;
                if (pi.Name.IndexOf("Tag", StringComparison.OrdinalIgnoreCase) < 0) continue;
                object v = null; try { v = pi.GetValue(h9, null); } catch { }
                if (v == null) continue;
                if (k10++ > 0) sb9.Append(",");
                sb9.Append("{\"p\":\"" + Esc(pi.Name) + "\",\"d\":" + DumpType(v, 0) + "}");
            }
            sb9.Append("],\"table\":");
            object tfx = Prop(h9.TagFolder, "DefaultTagTable");
            sb9.Append(tfx != null ? DumpType(tfx, 1) : "null");
            object tgx = tfx != null ? Prop(tfx, "Tags") : null;
            sb9.Append(",\"tagsComp\":");
            sb9.Append(tgx != null ? DumpType(tgx, 1) : "null");
            sb9.Append("}");
            return sb9.ToString();
        }

        // htagc|proj|HMI_1|connName;csv   (csv rows: name;datatype;plcTag)
        if (verb == "htagc")
        {
            HmiTarget h8 = GetHmi(devObj);
            if (h8 == null) return "{\"ok\":false,\"err\":\"no_hmi\"}";
            string spec8 = f.Length > 3 ? f[3].Trim('"') : "";
            string[] sp8 = spec8.Split(';');
            if (sp8.Length < 2) return "{\"ok\":false,\"err\":\"need_path\",\"usage\":\"conn;csv\"}";
            string conn8 = sp8[0].Trim();
            string csv8 = sp8[1].Trim();
            if (!File.Exists(csv8)) return "{\"ok\":false,\"err\":\"no_file\",\"msg\":\"" + Esc(csv8) + "\"}";
            object tf8 = h8.TagFolder;
            object tb8 = Prop(tf8, "DefaultTagTable");
            if (tb8 == null) return "{\"ok\":false,\"err\":\"no_table\"}";
            object tg8 = Prop(tb8, "Tags");
            if (tg8 == null) return "{\"ok\":false,\"err\":\"no_tags\"}";
            Type tt8 = tg8.GetType();
            List<string> sigs8 = new List<string>();
            MethodInfo cr8 = null;
            foreach (MethodInfo mi in tt8.GetMethods(BindingFlags.Public | BindingFlags.Instance | BindingFlags.DeclaredOnly))
            {
                if (mi.Name != "Create") continue;
                StringBuilder s8 = new StringBuilder();
                foreach (ParameterInfo pi in mi.GetParameters()) { if (s8.Length > 0) s8.Append(","); s8.Append(pi.ParameterType.Name + " " + pi.Name); }
                sigs8.Add(s8.ToString());
                if (cr8 == null && mi.GetParameters().Length >= 1) cr8 = mi;
            }
            if (cr8 == null) return "{\"ok\":false,\"err\":\"no_create\",\"type\":\"" + Esc(tt8.FullName) + "\"}";
            MethodInfo find8 = tt8.GetMethod("Find", new Type[] { typeof(string) });
            ParameterInfo[] ps8 = cr8.GetParameters();
            List<string> made8 = new List<string>(), err8 = new List<string>();
            foreach (string line in File.ReadAllLines(csv8))
            {
                string l8 = line.Trim();
                if (l8.Length == 0 || l8.StartsWith("#")) continue;
                string[] c8 = l8.Split(';');
                if (c8.Length < 3) continue;
                string nm8 = c8[0].Trim(), dt8 = c8[1].Trim(), pt8 = c8[2].Trim();
                if (find8 != null)
                {
                    try
                    {
                        object old8 = find8.Invoke(tg8, new object[] { nm8 });
                        if (old8 != null)
                        {
                            MethodInfo dl8 = old8.GetType().GetMethod("Delete", Type.EmptyTypes);
                            if (dl8 != null) dl8.Invoke(old8, null);
                        }
                    }
                    catch { }
                }
                object[] av8 = new object[ps8.Length];
                for (int i8 = 0; i8 < ps8.Length; i8++)
                {
                    string pn8 = ps8[i8].Name.ToLower();
                    Type tp8 = ps8[i8].ParameterType;
                    string val8 = null;
                    if (pn8.Contains("plc")) val8 = pt8;
                    else if (pn8.Contains("conn")) val8 = conn8;
                    else if (pn8.Contains("type")) val8 = dt8;
                    else if (pn8.Contains("name")) val8 = nm8;
                    if (val8 == null) { av8[i8] = tp8.IsValueType ? Activator.CreateInstance(tp8) : null; continue; }
                    if (tp8 == typeof(string)) { av8[i8] = val8; continue; }
                    object conv8 = null;
                    try { conv8 = Enum.Parse(tp8, val8, true); } catch { }
                    if (conv8 == null) { try { conv8 = Convert.ChangeType(val8, tp8); } catch { } }
                    av8[i8] = conv8 != null ? conv8 : (tp8.IsValueType ? Activator.CreateInstance(tp8) : null);
                }
                try
                {
                    object cr8v = cr8.Invoke(tg8, av8);
                    if (cr8v == null && find8 != null) { try { cr8v = find8.Invoke(tg8, new object[] { nm8 }); } catch { } }
                    if (cr8v != null)
                    {
                        foreach (PropertyInfo pp8 in cr8v.GetType().GetProperties(BindingFlags.Public | BindingFlags.Instance))
                        {
                            if (pp8.PropertyType != typeof(string) || !pp8.CanWrite) continue;
                            string pn2 = pp8.Name.ToLower();
                            string vv8 = null;
                            if (pn2.Contains("conn")) vv8 = conn8;
                            else if (pn2.Contains("plc")) vv8 = pt8;
                            else if (pn2.Contains("datatype")) vv8 = dt8;
                            if (vv8 == null) continue;
                            try { pp8.SetValue(cr8v, vv8, null); } catch { }
                        }
                    }
                    made8.Add(nm8);
                }
                catch (Exception ex8) { err8.Add(nm8 + " => " + Short(ex8)); }
            }
            return "{\"ok\":true,\"conn\":\"" + Esc(conn8) + "\",\"table\":\"" + Esc(Str(Prop(tb8, "Name"))) + "\",\"sigs\":[\"" + Join(sigs8) + "\"],\"made\":" + made8.Count + ",\"okNames\":[\"" + Join(made8) + "\"],\"errs\":[\"" + Join(err8) + "\"]}";
        }

        // htexp|proj|HMI_1|outFile   -> export default HMI tag table
        if (verb == "htexp")
        {
            HmiTarget h7 = GetHmi(devObj);
            if (h7 == null) return "{\"ok\":false,\"err\":\"no_hmi\"}";
            object tb7 = Prop(h7.TagFolder, "DefaultTagTable");
            if (tb7 == null) return "{\"ok\":false,\"err\":\"no_table\"}";
            string of7 = f.Length > 3 ? f[3].Trim('"') : Path.Combine(Path.GetTempPath(), "tia_htexp.xml");
            try
            {
                MethodInfo ex7 = tb7.GetType().GetMethod("Export", new Type[] { typeof(FileInfo), typeof(ExportOptions) });
                if (File.Exists(of7)) File.Delete(of7);
                ex7.Invoke(tb7, new object[] { new FileInfo(of7), ExportOptions.None });
                return "{\"ok\":true,\"file\":\"" + Esc(of7) + "\",\"size\":" + (new FileInfo(of7)).Length + "}";
            }
            catch (Exception ex) { return "{\"ok\":false,\"err\":\"export_failed\",\"msg\":\"" + Esc(Short(ex)) + "\"}"; }
        }

        // htim|proj|HMI_1|inFile    -> import HMI tag table
        if (verb == "htim")
        {
            HmiTarget h6 = GetHmi(devObj);
            if (h6 == null) return "{\"ok\":false,\"err\":\"no_hmi\"}";
            object tb6 = Prop(h6.TagFolder, "DefaultTagTable");
            if (tb6 == null) return "{\"ok\":false,\"err\":\"no_table\"}";
            object tg6 = Prop(tb6, "Tags");
            string in6 = f.Length > 3 ? f[3].Trim('"') : "";
            if (!File.Exists(in6)) return "{\"ok\":false,\"err\":\"no_file\",\"msg\":\"" + Esc(in6) + "\"}";
            try
            {
                object tgt6 = Prop(h6.TagFolder, "TagTables");
                if (tgt6 == null) tgt6 = tg6;
                MethodInfo im6 = tgt6.GetType().GetMethod("Import", new Type[] { typeof(FileInfo), typeof(ImportOptions) });
                object got6 = im6.Invoke(tgt6, new object[] { new FileInfo(in6), ImportOptions.Override });
                int n6 = 0; List<string> nm6 = new List<string>();
                IEnumerable ie6 = got6 as IEnumerable;
                if (ie6 != null) foreach (object o6 in ie6) { n6++; nm6.Add(Str(Prop(o6, "Name"))); }
                return "{\"ok\":true,\"imported\":" + n6 + ",\"names\":[\"" + Join(nm6) + "\"]}";
            }
            catch (Exception ex) { return "{\"ok\":false,\"err\":\"import_failed\",\"msg\":\"" + Esc(Short(ex)) + "\"}"; }
        }

        // sdel|proj|HMI_1|name1,name2  -> delete screens by exact name (recursive)
        if (verb == "sdel")
        {
            HmiTarget hsd = GetHmi(devObj);
            if (hsd == null) return "{\"ok\":false,\"err\":\"no_hmi\"}";
            List<Screen> allS = new List<Screen>();
            WalkHmi(hsd.ScreenFolder, allS, 0);
            string[] want = f.Length > 3 ? f[3].Split(',') : new string[0];
            StringBuilder db = new StringBuilder("{\"ok\":true,\"deleted\":[");
            int dn = 0;
            foreach (Screen s in allS)
            {
                foreach (string w in want)
                {
                    if (s.Name == w.Trim())
                    {
                        if (dn++ > 0) db.Append(",");
                        db.Append("\"" + Esc(s.Name) + "\"");
                        s.Delete();
                        break;
                    }
                }
            }
            db.Append("],\"total\":" + dn + "}");
            return db.ToString();
        }

        // tpls|proj|HMI_1|  -> list ScreenTemplateFolder props & template items
        if (verb == "tpls")
        {
            HmiTarget ht = GetHmi(devObj);
            if (ht == null) return "{\"ok\":false,\"err\":\"no_hmi\"}";
            object tf = Prop(ht, "ScreenTemplateFolder");
            if (tf == null) return "{\"ok\":false,\"err\":\"no_tpl_folder\"}";
            StringBuilder sb = new StringBuilder("{\"ok\":true,\"t\":\"" + Esc(tf.GetType().Name) + "\",\"props\":[");
            int k = 0;
            foreach (PropertyInfo pi in tf.GetType().GetProperties())
            {
                if (pi.GetIndexParameters().Length > 0) continue;
                if (k++ > 0) sb.Append(",");
                sb.Append("\"" + Esc(pi.Name) + ":" + Esc(pi.PropertyType.Name) + "\"");
            }
            sb.Append("],\"items\":[");
            int m = 0;
            foreach (PropertyInfo pi in tf.GetType().GetProperties())
            {
                if (pi.GetIndexParameters().Length > 0) continue;
                object v = null; try { v = pi.GetValue(tf, null); } catch { }
                IEnumerable ie = v as IEnumerable;
                if (ie == null) continue;
                foreach (object it in ie)
                {
                    if (m++ > 0) sb.Append(",");
                    sb.Append("{\"via\":\"" + Esc(pi.Name) + "\",\"t\":\"" + Esc(it.GetType().Name) + "\",\"n\":\"" + Esc(Str(Prop(it, "Name"))) + "\"}");
                }
            }
            sb.Append("]}");
            return sb.ToString();
        }

        // tpldel|proj|HMI_1|Template_1
        if (verb == "tpldel")
        {
            HmiTarget ht2 = GetHmi(devObj);
            if (ht2 == null) return "{\"ok\":false,\"err\":\"no_hmi\"}";
            string want2 = f.Length > 3 ? f[3].Trim('"') : "";
            object tf2 = Prop(ht2, "ScreenTemplateFolder");
            if (tf2 == null) return "{\"ok\":false,\"err\":\"no_tpl_folder\"}";
            foreach (PropertyInfo pi in tf2.GetType().GetProperties())
            {
                if (pi.GetIndexParameters().Length > 0) continue;
                object v = null; try { v = pi.GetValue(tf2, null); } catch { }
                IEnumerable ie = v as IEnumerable;
                if (ie == null) continue;
                System.Collections.ArrayList hits = new System.Collections.ArrayList();
                foreach (object it in ie) if (Str(Prop(it, "Name")) == want2) hits.Add(it);
                if (hits.Count == 0) continue;
                foreach (object it in hits)
                {
                    try
                    {
                        MethodInfo md = it.GetType().GetMethod("Delete", Type.EmptyTypes);
                        if (md == null) return "{\"ok\":false,\"err\":\"no_delete\"}";
                        md.Invoke(it, null);
                        return "{\"ok\":true,\"deleted\":\"" + Esc(want2) + "\",\"via\":\"" + Esc(pi.Name) + "\"}";
                    }
                    catch (Exception e)
                    {
                        Exception x = e; while (x.InnerException != null) x = x.InnerException;
                        return "{\"ok\":false,\"err\":\"del_failed\",\"msg\":\"" + Esc(x.Message) + "\"}";
                    }
                }
            }
            return "{\"ok\":false,\"err\":\"not_found\"}";
        }

        // htdel|proj|HMI_1|substring   -> delete HMI tags whose name contains substring ("" = all)
        if (verb == "htdel")
        {
            HmiTarget hd = GetHmi(devObj);
            if (hd == null) return "{\"ok\":false,\"err\":\"no_hmi\"}";
            object tbd = Prop(hd.TagFolder, "DefaultTagTable");
            object tgd = tbd != null ? Prop(tbd, "Tags") : null;
            if (tgd == null) return "{\"ok\":false,\"err\":\"no_tags\"}";
            string patd = f.Length > 3 ? f[3].Trim('"') : "";
            List<object> snap = new List<object>();
            IEnumerable ied = tgd as IEnumerable;
            if (ied != null) foreach (object od in ied) snap.Add(od);
            int deld = 0; List<string> errd = new List<string>();
            foreach (object od in snap)
            {
                string nmd = Str(Prop(od, "Name"));
                if (patd.Length > 0 && nmd.IndexOf(patd, StringComparison.OrdinalIgnoreCase) < 0) continue;
                try
                {
                    MethodInfo dmd = od.GetType().GetMethod("Delete", Type.EmptyTypes);
                    if (dmd != null) { dmd.Invoke(od, null); deld++; }
                }
                catch { errd.Add(nmd); }
            }
            return "{\"ok\":true,\"deleted\":" + deld + ",\"failed\":[\"" + Join(errd) + "\"]}";
        }

        if (verb == "compile")
        {
            return CompileDevice(devObj);
        }

        PlcSoftware plc = GetPlc(devObj);
        if (plc == null) return "{\"ok\":false,\"err\":\"no_plc\",\"device\":\"" + Esc(devObj.Name) + "\"}";

        // plctags|proj|PLC_1  -> list PLC tag tables and tag names
        if (verb == "plctags")
        {
            object lg = Prop(plc, "TagTableGroup");
            object tabs = Prop(lg, "TagTables");
            StringBuilder sb = new StringBuilder("{\"ok\":true,\"tables\":[");
            int i = 0;
            foreach (object tt in AsList(tabs))
            {
                if (i++ > 0) sb.Append(",");
                sb.Append("{\"n\":\"" + Esc(Str(Prop(tt, "Name"))) + "\",\"tags\":[");
                int j = 0;
                foreach (object tg in AsList(Prop(tt, "Tags")))
                {
                    if (j++ > 0) sb.Append(",");
                    sb.Append("\"" + Esc(Str(Prop(tg, "Name"))) + "\"");
                }
                sb.Append("]}");
            }
            sb.Append("]}");
            return sb.ToString();
        }

        // tagtabdel|proj|PLC_1|表名  -> 删除指定 PLC 变量表
        if (verb == "tagtabdel")
        {
            string tnd = f.Length > 3 ? f[3].Trim('"') : "";
            PlcTagTable tbd = null;
            foreach (PlcTagTable tt in plc.TagTableGroup.TagTables) { if (tt.Name == tnd) { tbd = tt; break; } }
            if (tbd == null) return "{\"ok\":false,\"err\":\"no_table\",\"msg\":\"" + Esc(tnd) + "\"}";
            try
            {
                MethodInfo dmt = tbd.GetType().GetMethod("Delete", Type.EmptyTypes);
                if (dmt != null) { dmt.Invoke(tbd, null); return "{\"ok\":true,\"deleted\":\"" + Esc(tnd) + "\"}"; }
                return "{\"ok\":false,\"err\":\"no_delete_method\"}";
            }
            catch (Exception ex) { return "{\"ok\":false,\"err\":\"del_failed\",\"msg\":\"" + Esc(Short(ex)) + "\"}"; }
        }

        // srclist|proj|PLC_1  -> 列出外部源
        if (verb == "srclist")
        {
            List<string> snl = new List<string>();
            foreach (PlcExternalSource s in plc.ExternalSourceGroup.ExternalSources) snl.Add(s.Name);
            return "{\"ok\":true,\"sources\":[\"" + Join(snl) + "\"]}";
        }

        // srcdel|proj|PLC_1|源名  -> 删除外部源
        if (verb == "srcdel")
        {
            string sn = f.Length > 3 ? f[3].Trim('"') : "";
            PlcExternalSource src = plc.ExternalSourceGroup.ExternalSources.Find(sn);
            if (src == null) return "{\"ok\":false,\"err\":\"no_source\",\"msg\":\"" + Esc(sn) + "\"}";
            try { src.Delete(); return "{\"ok\":true,\"deleted\":\"" + Esc(sn) + "\"}"; }
            catch (Exception ex) { return "{\"ok\":false,\"err\":\"del_failed\",\"msg\":\"" + Esc(Short(ex)) + "\"}"; }
        }

        if (verb == "blocks")
        {
            List<string> names = new List<string>();
            Collect(plc.BlockGroup, names);
            return "{\"ok\":true,\"device\":\"" + Esc(devObj.Name) + "\",\"count\":" + names.Count + ",\"blocks\":[\"" + Join(names) + "\"]}";
        }

        if (verb == "export")
        {
            string outDir = f.Length > 3 ? f[3].Trim('"') : Path.Combine(Path.GetTempPath(), "tia_export");
            if (!Directory.Exists(outDir)) Directory.CreateDirectory(outDir);
            List<PlcBlock> blocks = new List<PlcBlock>();
            CollectBlocks(plc.BlockGroup, blocks);
            int ok = 0, bad = 0;
            string err1 = null;
            foreach (PlcBlock b in blocks)
            {
                try
                {
                    string bf = Path.Combine(outDir, Safe(b.Name) + ".xml");
                    if (File.Exists(bf)) File.Delete(bf);
                    b.Export(new FileInfo(bf), ExportOptions.None); ok++;
                }
                catch (Exception ex) { bad++; if (err1 == null) err1 = ex.GetType().Name + ": " + ex.Message; }
            }
            return "{\"ok\":true,\"device\":\"" + Esc(devObj.Name) + "\",\"exported\":" + ok + ",\"failed\":" + bad + ",\"dir\":\"" + Esc(outDir) + "\",\"err1\":\"" + Esc(err1) + "\"}";
        }

        if (verb == "bimp")
        {
            string file = f.Length > 3 ? f[3].Trim('"') : "";
            if (!File.Exists(file)) return "{\"ok\":false,\"err\":\"no_file\",\"msg\":\"" + Esc(file) + "\"}";
            IList<PlcBlock> got = plc.BlockGroup.Blocks.Import(new FileInfo(file), ImportOptions.Override);
            StringBuilder rb = new StringBuilder("{\"ok\":true,\"imported\":" + got.Count + ",\"names\":[");
            for (int i = 0; i < got.Count; i++) { if (i > 0) rb.Append(","); rb.Append("\"" + Esc(got[i].Name) + "\""); }
            rb.Append("]}");
            return rb.ToString();
        }

        // scl|工程|PLC_1|源名;源文件   -> 从 SCL 外部源生成块（V15 ExternalSource API）
        if (verb == "scl")
        {
            string specS = f.Length > 3 ? f[3].Trim('"') : "";
            string[] aS = specS.Split(';');
            if (aS.Length < 2) return "{\"ok\":false,\"err\":\"need_path\",\"usage\":\"源名;源文件\"}";
            string srcName = aS[0].Trim(), srcFile = aS[1].Trim();
            if (!File.Exists(srcFile)) return "{\"ok\":false,\"err\":\"no_file\",\"msg\":\"" + Esc(srcFile) + "\"}";
            try
            {
                PlcExternalSource existing = plc.ExternalSourceGroup.ExternalSources.Find(srcName);
                if (existing != null) existing.Delete();
                PlcExternalSource src = plc.ExternalSourceGroup.ExternalSources.CreateFromFile(srcName, srcFile);
                src.GenerateBlocksFromSource();
                return "{\"ok\":true,\"source\":\"" + Esc(srcName) + "\",\"generated\":true}";
            }
            catch (Exception ex)
            {
                return "{\"ok\":false,\"err\":\"scl_failed\",\"msg\":\"" + Esc(Short(ex)) + "\"}";
            }
        }

        // tag|工程|PLC_1|表格名;csv文件(csv 每行: 名称;数据类型;地址)
        if (verb == "tag")
        {
            string specT = f.Length > 3 ? f[3].Trim('"') : "";
            string[] aT = specT.Split(';');
            if (aT.Length < 2) return "{\"ok\":false,\"err\":\"need_path\",\"usage\":\"表格名;csv文件\"}";
            string tn = aT[0].Trim();
            string csvF = aT[1].Trim();
            if (!File.Exists(csvF)) return "{\"ok\":false,\"err\":\"no_file\",\"msg\":\"" + Esc(csvF) + "\"}";
            PlcTagTable tbl = null;
            foreach (PlcTagTable t in plc.TagTableGroup.TagTables) { if (t.Name == tn) tbl = t; }
            if (tbl == null) tbl = plc.TagTableGroup.TagTables.Create(tn);
            int made = 0; List<string> nms = new List<string>();
            string[] rowsT = File.ReadAllLines(csvF);
            for (int q = 0; q < rowsT.Length; q++)
            {
                string r0 = rowsT[q].Trim();
                if (r0.Length == 0 || r0.StartsWith("#")) continue;
                string[] c0 = r0.Split(';');
                if (c0.Length < 3) continue;
                string nmT = c0[0].Trim(), dtT = c0[1].Trim(), adT = c0[2].Trim();
                PlcTag oldT = null;
                try { oldT = tbl.Tags.Find(nmT); }
                catch { }
                if (oldT != null) { try { oldT.Delete(); } catch { } }
                PlcTag nt = tbl.Tags.Create(nmT, dtT, adT);
                if (c0.Length >= 4 && c0[3].Trim().Length > 0 && nt != null && nt.Comment != null)
                {
                    foreach (MultilingualTextItem mli in nt.Comment.Items) mli.Text = c0[3].Trim();
                }
                made++; nms.Add(nmT);
            }
            return "{\"ok\":true,\"table\":\"" + Esc(tbl.Name) + "\",\"created\":" + made + ",\"names\":[\"" + Join(nms) + "\"]}";
        }

        // instdb|工程|PLC_1|名称;编号;所属块
        if (verb == "instdb")
        {
            string spec = f.Length > 3 ? f[3].Trim('"') : "";
            string[] a = spec.Split(';');
            if (a.Length < 3) return "{\"ok\":false,\"err\":\"need_path\",\"usage\":\"名称;编号;所属块\"}";
            string nm = a[0].Trim();
            int num = 0;
            try { num = int.Parse(a[1].Trim()); }
            catch { return "{\"ok\":false,\"err\":\"bad_number\",\"msg\":\"" + Esc(a[1]) + "\"}"; }
            string of = a[2].Trim();
            try
            {
                InstanceDB db = plc.BlockGroup.Blocks.CreateInstanceDB(nm, false, num, of);
                return "{\"ok\":true,\"created\":\"" + Esc(db.Name) + "\",\"instanceOf\":\"" + Esc(of) + "\",\"num\":" + db.Number + "}";
            }
            catch (Exception ex) { return "{\"ok\":false,\"err\":\"create_failed\",\"msg\":\"" + Esc(Short(ex)) + "\"}"; }
        }

        // sysblocks|工程|PLC_1
        if (verb == "sysblocks")
        {
            List<string> s1 = new List<string>();
            CollectSys(plc.BlockGroup, s1);
            return "{\"ok\":true,\"device\":\"" + Esc(devObj.Name) + "\",\"count\":" + s1.Count + ",\"blocks\":[\"" + Join(s1) + "\"]}";
        }

        // exp1|工程|PLC_1|块名;输出文件
        if (verb == "exp1")
        {
            string spec1 = f.Length > 3 ? f[3].Trim('"') : "";
            string[] a1 = spec1.Split(';');
            if (a1.Length < 2) return "{\"ok\":false,\"err\":\"need_path\",\"usage\":\"块名;输出文件\"}";
            PlcBlock fb = FindBlock(plc.BlockGroup, a1[0].Trim());
            if (fb == null) return "{\"ok\":false,\"err\":\"no_block\",\"msg\":\"" + Esc(a1[0]) + "\"}";
            string dest = a1[1].Trim();
            try
            {
                if (File.Exists(dest)) File.Delete(dest);
                fb.Export(new FileInfo(dest), ExportOptions.None);
            }
            catch (Exception ex) { return "{\"ok\":false,\"err\":\"export_failed\",\"msg\":\"" + Esc(Short(ex)) + "\"}"; }
            return "{\"ok\":true,\"exported\":\"" + Esc(fb.Name) + "\",\"file\":\"" + Esc(dest) + "\"}";
        }

        if (verb == "bdel")
        {
            string bn = f.Length > 3 ? f[3].Trim('"') : "";
            List<PlcBlock> all = new List<PlcBlock>();
            CollectBlocks(plc.BlockGroup, all);
            int hit = 0;
            foreach (PlcBlock b in all)
            {
                if (b.Name == bn) { b.Delete(); hit++; }
            }
            if (hit == 0) return "{\"ok\":false,\"err\":\"no_block\",\"msg\":\"" + Esc(bn) + "\"}";
            return "{\"ok\":true,\"deleted\":" + hit + ",\"name\":\"" + Esc(bn) + "\"}";
        }

        // plcsim|工程|PLC_1  -> 在当前会话拉起 PLCSIM 虚拟 CPU
        if (verb == "plcsim")
        {
            string exe = Environment.GetEnvironmentVariable("TIA_PLCSIM_EXE");
            if (string.IsNullOrEmpty(exe)) exe = @"C:\Program Files\Siemens\Automation\S7-PLCSIM V15\Bin\Siemens.Simatic.PlcSim.Compact.exe";
            bool running = false;
            foreach (Process p in Process.GetProcesses())
            { if (p.ProcessName.IndexOf("PlcSim", StringComparison.OrdinalIgnoreCase) >= 0) { running = true; break; } }
            if (!running && File.Exists(exe)) { Process.Start(exe); System.Threading.Thread.Sleep(15000); }
            return "{\"ok\":true,\"wasRunning\":" + (running ? "true" : "false") + ",\"exeExists\":" + (File.Exists(exe) ? "true" : "false") + "}";
        }

        // dlcfg|工程|PLC_1  -> 导出下载配置树（模式/接口/子网/目标）
        if (verb == "dlcfg")
        {
            DownloadProvider dp0 = null;
            try { dp0 = GetDl(plc, devObj); } catch { }
            if (dp0 == null) return "{\"ok\":false,\"err\":\"no_download_service\"}";
            ConnectionConfiguration cfg0 = dp0.Configuration;
            if (cfg0 == null) return "{\"ok\":false,\"err\":\"no_configuration\"}";
            bool c0 = false;
            try { object v0 = Prop(cfg0, "IsConfigured"); if (v0 != null) c0 = (bool)v0; } catch { }
            StringBuilder sb0 = new StringBuilder("{\"ok\":true,\"configured\":" + (c0 ? "true" : "false") + ",\"modes\":[");
            int mi = 0;
            foreach (object m in AsList(Prop(cfg0, "Modes")))
            {
                if (mi++ > 0) sb0.Append(",");
                sb0.Append("{\"name\":\"" + Esc(Str(Prop(m, "Name"))) + "\",\"ifaces\":[");
                int pi = 0;
                foreach (object pc in AsList(Prop(m, "PcInterfaces")))
                {
                    if (pi++ > 0) sb0.Append(",");
                    sb0.Append("{\"name\":\"" + Esc(Str(Prop(pc, "Name"))) + "\",\"subnets\":[");
                    int si = 0;
                    foreach (object sn in AsList(Prop(pc, "Subnets")))
                    {
                        if (si++ > 0) sb0.Append(",");
                        sb0.Append("{\"name\":\"" + Esc(Str(Prop(sn, "Name"))) + "\",\"addrs\":[");
                        int ai = 0;
                        foreach (object ad in AsList(Prop(sn, "Addresses")))
                        { if (ai++ > 0) sb0.Append(","); sb0.Append("\"" + Esc(Str(Prop(ad, "Name"))) + "\""); }
                        sb0.Append("]}");
                    }
                    sb0.Append("],\"targets\":[");
                    int ti = 0;
                    foreach (object tg in AsList(Prop(pc, "TargetInterfaces")))
                    { if (ti++ > 0) sb0.Append(","); sb0.Append("\"" + Esc(Str(Prop(tg, "Name"))) + "\""); }
                    sb0.Append("]}");
                }
                sb0.Append("]}");
            }
            sb0.Append("]}");
            return sb0.ToString();
        }

        // dl|工程|PLC_1|模式;接口[;地址]  -> 应用到配置并下载软件
        if (verb == "dl")
        {
            string spec2 = f.Length > 3 ? f[3].Trim('"') : "";
            string[] a2 = spec2.Split(';');
            if (a2.Length < 2) return "{\"ok\":false,\"err\":\"need_path\",\"usage\":\"模式;接口;地址\"}";
            DownloadProvider dp2 = null;
            try { dp2 = GetDl(plc, devObj); } catch { }
            if (dp2 == null) return "{\"ok\":false,\"err\":\"no_download_service\"}";
            ConnectionConfiguration cfg2 = dp2.Configuration;
            if (cfg2 == null) return "{\"ok\":false,\"err\":\"no_configuration\"}";
            object pick = null, pickIf = null;
            foreach (object m in AsList(Prop(cfg2, "Modes")))
                if (Str(Prop(m, "Name")).IndexOf(a2[0].Trim(), StringComparison.OrdinalIgnoreCase) >= 0) { pick = m; break; }
            if (pick == null) return "{\"ok\":false,\"err\":\"no_mode\",\"msg\":\"" + Esc(a2[0]) + "\"}";
            foreach (object pc in AsList(Prop(pick, "PcInterfaces")))
                if (Str(Prop(pc, "Name")).IndexOf(a2[1].Trim(), StringComparison.OrdinalIgnoreCase) >= 0) { pickIf = pc; break; }
            if (pickIf == null) return "{\"ok\":false,\"err\":\"no_iface\",\"msg\":\"" + Esc(a2[1]) + "\"}";
            string addr = a2.Length > 2 ? a2[2].Trim() : "";
            object target = null;
            if (addr.Length > 0)
            {
                foreach (object sn in AsList(Prop(pickIf, "Subnets")))
                {
                    if (target != null) break;
                    foreach (object ad in AsList(Prop(sn, "Addresses")))
                        if (Str(Prop(ad, "Name")).IndexOf(addr, StringComparison.OrdinalIgnoreCase) >= 0) { target = ad; break; }
                }
            }
            if (target == null)
                foreach (object tg in AsList(Prop(pickIf, "TargetInterfaces"))) { target = tg; break; }
            if (target == null) return "{\"ok\":false,\"err\":\"no_target\",\"mode\":\"" + Esc(Str(Prop(pick, "Name"))) + "\",\"iface\":\"" + Esc(Str(Prop(pickIf, "Name"))) + "\"}";
            ApplyCfg(cfg2, target);
            IConfiguration dlc = (IConfiguration)target;
            DownloadResult dr = dp2.Download(dlc, null, null, DownloadOptions.Software);
            StringBuilder rb2 = new StringBuilder("{\"ok\":true,\"state\":\"" + Esc(dr.State.ToString()) + "\",\"err\":" + dr.ErrorCount + ",\"warn\":" + dr.WarningCount + ",\"ms\":[");
            int k2 = 0;
            try
            {
                foreach (DownloadResultMessage dm in dr.Messages)
                {
                    if (k2++ > 0) rb2.Append(",");
                    rb2.Append("{\"s\":\"" + Esc(dm.State.ToString()) + "\",\"d\":\"" + Esc(dm.Message) + "\"}");
                }
            }
            catch { }
            rb2.Append("]}");
            return rb2.ToString();
        }

        return "{\"ok\":false,\"err\":\"bad_verb\",\"msg\":\"" + Esc(verb) + "\"}";
    }

    static DownloadProvider GetDl(PlcSoftware plc, Device dev)
    {
        try { DownloadProvider a = plc.GetService<DownloadProvider>(); if (a != null) return a; } catch { }
        try { DownloadProvider b = dev.GetService<DownloadProvider>(); if (b != null) return b; } catch { }
        foreach (DeviceItem di in dev.DeviceItems)
        {
            try { DownloadProvider c = di.GetService<DownloadProvider>(); if (c != null) return c; } catch { }
        }
        return null;
    }

    static string DumpType(object o, int depth)
    {
        Type t = o.GetType();
        StringBuilder sb = new StringBuilder("{\"t\":\"" + Esc(t.Name) + "\",\"meth\":[");
        int k = 0;
        foreach (MethodInfo mi in t.GetMethods(BindingFlags.Public | BindingFlags.Instance | BindingFlags.DeclaredOnly))
        {
            if (mi.Name.StartsWith("get_") || mi.Name.StartsWith("set_")) continue;
            if (mi.Name == "Equals" || mi.Name == "GetHashCode" || mi.Name == "ToString" || mi.Name == "GetType") continue;
            StringBuilder ps = new StringBuilder();
            foreach (ParameterInfo pi in mi.GetParameters()) { if (ps.Length > 0) ps.Append(","); ps.Append(pi.ParameterType.Name); }
            if (k++ > 0) sb.Append(",");
            sb.Append("\"" + Esc(mi.Name + "(" + ps.ToString() + ")") + "\"");
        }
        sb.Append("],\"props\":[");
        k = 0;
        foreach (PropertyInfo pi in t.GetProperties(BindingFlags.Public | BindingFlags.Instance))
        {
            if (pi.GetIndexParameters().Length > 0) continue;
            if (k++ > 0) sb.Append(",");
            sb.Append("\"" + Esc(pi.Name + ":" + pi.PropertyType.Name) + "\"");
        }
        sb.Append("]");
        if (depth == 0)
        {
            IEnumerable ie = o as IEnumerable;
            int c = 0; string kid = "";
            if (ie != null) foreach (object x in ie) { c++; if (c == 1) kid = DumpType(x, 1); }
            sb.Append(",\"cnt\":" + c);
            if (kid != "") sb.Append(",\"kid\":" + kid);
        }
        sb.Append("}");
        return sb.ToString();
    }

    static object Prop(object o, string n)
    {
        if (o == null) return null;
        try { PropertyInfo pi = o.GetType().GetProperty(n); if (pi == null) return null; return pi.GetValue(o, null); }
        catch { return null; }
    }

    static string Str(object o) { return o == null ? "" : o.ToString(); }

    static IEnumerable AsList(object o) { return o as IEnumerable; }

    static void ApplyCfg(object cfg, object target)
    {
        foreach (MethodInfo mi in cfg.GetType().GetMethods())
        {
            if (mi.Name != "ApplyConfiguration") continue;
            ParameterInfo[] ps = mi.GetParameters();
            if (ps.Length != 1) continue;
            if (ps[0].ParameterType.IsInstanceOfType(target)) { mi.Invoke(cfg, new object[] { target }); return; }
        }
        throw new InvalidOperationException("no ApplyConfiguration overload for " + target.GetType().Name);
    }

    static string Devs()
    {
        StringBuilder sb = new StringBuilder("{\"ok\":true,\"count\":" + _proj.Devices.Count + ",\"devices\":[");
        int i = 0;
        foreach (Device d in _proj.Devices)
        {
            if (i++ > 0) sb.Append(",");
            string hmi = "none";
            foreach (DeviceItem di in d.DeviceItems)
            {
                SoftwareContainer sc = null;
                try { sc = di.GetService<SoftwareContainer>(); } catch { }
                if (sc == null || sc.Software == null) continue;
                Type st = sc.Software.GetType();
                if (sc.Software is HmiTarget) { hmi = "hmi:" + di.Name; break; }
                else hmi = "sw:" + st.Name + "@" + di.Name;
            }
            sb.Append("{\"n\":\"" + Esc(d.Name) + "\",\"type\":\"" + Esc(d.TypeIdentifier) + "\",\"hmi\":\"" + Esc(hmi) + "\",\"items\":" + d.DeviceItems.Count + "}");
        }
        sb.Append("]}");
        return sb.ToString();
    }

    static HmiTarget GetHmi(Device d)
    {
        foreach (DeviceItem di in d.DeviceItems)
        {
            SoftwareContainer sc = null;
            try { sc = di.GetService<SoftwareContainer>(); } catch { }
            if (sc != null && sc.Software is HmiTarget) return (HmiTarget)sc.Software;
        }
        return null;
    }

    static void WalkHmi(object folder, List<Screen> outp, int depth)
    {
        if (folder == null || depth > 8) return;
        foreach (PropertyInfo pi in folder.GetType().GetProperties())
        {
            if (pi.GetIndexParameters().Length > 0) continue;
            object v = null;
            try { v = pi.GetValue(folder, null); } catch { }
            if (v == null) continue;
            IEnumerable en = v as IEnumerable;
            if (en == null) continue;
            List<object> subs = new List<object>();
            foreach (object o in en)
            {
                if (o is Screen) outp.Add((Screen)o);
                else subs.Add(o);
            }
            if (pi.Name.IndexOf("Folder", StringComparison.OrdinalIgnoreCase) >= 0)
                foreach (object sub in subs) WalkHmi(sub, outp, depth + 1);
        }
    }

    static void EnsurePortal(string realPath)
    {
        if (_portal != null) return;
        if (TryAttach(realPath)) return;
        for (int i = 0; i < 2; i++)
        {
            try { _portal = new TiaPortal(TiaPortalMode.WithoutUserInterface); return; }
            catch { KillStale(); System.Threading.Thread.Sleep(3000); }
        }
        _portal = new TiaPortal(TiaPortalMode.WithoutUserInterface);
    }

    static bool SameFile(string a, string b)
    {
        if (a == null || b == null) return false;
        try { return string.Equals(Path.GetFullPath(a).TrimEnd('\\'), Path.GetFullPath(b).TrimEnd('\\'), StringComparison.OrdinalIgnoreCase); }
        catch { return string.Equals(a, b, StringComparison.OrdinalIgnoreCase); }
    }

    static bool TryAttach(string realPath)
    {
        if (realPath == null || realPath.Length == 0) return false;
        try
        {
            IList<TiaPortalProcess> procs = TiaPortal.GetProcesses();
            foreach (TiaPortalProcess tp in procs)
            {
                try
                {
                    string pp = "";
                    try { if (tp.ProjectPath != null) pp = tp.ProjectPath.FullName; } catch { }
                    if (pp.Length == 0 || !SameFile(pp, realPath)) continue;
                    TiaPortal p = tp.Attach();
                    Project match = null;
                    foreach (Project pr in p.Projects)
                    {
                        try { if (SameFile(pr.Path.FullName, realPath)) { match = pr; break; } } catch { }
                    }
                    if (match == null) { try { if (p.Projects.Count > 0) match = p.Projects[0]; } catch { } }
                    if (match == null) { try { p.Dispose(); } catch { } continue; }
                    _portal = p; _proj = match; _path = realPath; _attached = true; _attachedPid = tp.Id;
                    return true;
                }
                catch { }
            }
        }
        catch { }
        return false;
    }

    static void KillStale()
    {
        try
        {
            foreach (Process p in Process.GetProcessesByName("Siemens.Automation.Portal"))
            {
                try { if (p.MainWindowHandle != IntPtr.Zero) continue; p.Kill(); } catch { }
            }
        }
        catch { }
        System.Threading.Thread.Sleep(2000);
    }

    static string ResolveProj(string p)
    {
        if (File.Exists(p)) return p;
        if (Directory.Exists(p))
        {
            string[] f = Directory.GetFiles(p, "*.ap15");
            if (f.Length > 0) return f[0];
        }
        return null;
    }

    static void EnsureProj(string path)
    {
        if (_proj != null && SameFile(_path, path)) return;
        if (_attached)
        {
            Project found = null;
            foreach (Project pr in _portal.Projects)
            {
                try
                {
                    if (SameFile(pr.Path.FullName, path) || string.Equals(pr.Name, Path.GetFileNameWithoutExtension(path), StringComparison.OrdinalIgnoreCase)) { found = pr; break; }
                }
                catch { }
            }
            if (found == null) throw new InvalidOperationException("project is not open in attached TIA: " + path);
            _proj = found; _path = path;
            return;
        }
        CloseProj();
        _proj = _portal.Projects.Open(new FileInfo(path));
        _path = _proj.Path.FullName;
    }

    static void Detach()
    {
        if (_attached)
        {
            try { if (_portal != null) _portal.Dispose(); } catch { }
            _portal = null; _proj = null; _path = ""; _attached = false; _attachedPid = 0;
            return;
        }
        CloseProj();
        ClosePortal();
    }

    static void CloseProj()
    {
        if (_proj != null) { try { _proj.Close(); } catch { } _proj = null; _path = ""; }
    }

    static void ClosePortal()
    {
        if (_portal != null) { try { _portal.Dispose(); } catch { } _portal = null; }
    }

    static string Doctor()
    {
        StringBuilder ps = new StringBuilder("[");
        int i = 0;
        try
        {
            foreach (TiaPortalProcess tp in TiaPortal.GetProcesses())
            {
                if (i++ > 0) ps.Append(",");
                string pp = "";
                try { if (tp.ProjectPath != null) pp = tp.ProjectPath.FullName; } catch { }
                ps.Append("{\"id\":" + tp.Id + ",\"mode\":\"" + Esc(Str(tp.Mode)) + "\",\"project\":\"" + Esc(pp) + "\"}");
            }
        }
        catch { }
        ps.Append("]");
        return "{\"ok\":true,\"version\":\"" + Esc(typeof(TiaPortal).Assembly.GetName().Version.ToString()) + "\",\"attached\":" + (_attached ? "true" : "false") + ",\"processes\":" + ps.ToString() + "}";
    }

    static ICompilable GetCompilable(Device devObj)
    {
        ICompilable cp = null;
        try { cp = devObj.GetService<ICompilable>(); } catch { }
        if (cp == null)
            foreach (DeviceItem di in devObj.DeviceItems)
            {
                try { ICompilable s = di.GetService<ICompilable>(); if (s != null) { cp = s; break; } } catch { }
            }
        return cp;
    }

    static string CompileDevice(Device devObj)
    {
        ICompilable cp = GetCompilable(devObj);
        if (cp == null) return "{\"ok\":false,\"err\":\"no_compile_service\",\"device\":\"" + Esc(devObj.Name) + "\"}";
        CompilerResult r = cp.Compile();
        int msgs = 0; StringBuilder mb = new StringBuilder("[");
        int k = 0;
        try { msgs = r.Messages.Count; FlatMsgs(r.Messages, mb, ref k, 0); } catch { }
        mb.Append("]");
        int errs = 0, warns = 0;
        bool parsed = false;
        try { parsed = TrySummary(r.Messages, ref errs, ref warns, 0); } catch { }
        if (!parsed) { try { CountStates(r.Messages, ref errs, ref warns, 0); } catch { } }
        return "{\"ok\":true,\"device\":\"" + Esc(devObj.Name) + "\",\"state\":\"" + r.State + "\",\"errors\":" + errs + ",\"warnings\":" + warns + ",\"messages\":" + msgs + ",\"ms\":" + mb.ToString() + "}";
    }

    static string CompileAll()
    {
        StringBuilder sb = new StringBuilder("{\"ok\":true,\"results\":[");
        int i = 0;
        foreach (Device d in _proj.Devices)
        {
            if (i++ > 0) sb.Append(",");
            try { sb.Append(CompileDevice(d)); }
            catch (Exception e) { sb.Append("{\"ok\":false,\"device\":\"" + Esc(d.Name) + "\",\"err\":\"" + Esc(Short(e)) + "\"}"); }
        }
        sb.Append("]}");
        return sb.ToString();
    }

    static Device FindDevice(Project p, string name)
    {
        if (name.Length == 0) { foreach (Device d0 in p.Devices) return d0; return null; }
        foreach (Device d in p.Devices)
            if (string.Equals(d.Name, name, StringComparison.OrdinalIgnoreCase)) return d;
        foreach (Device d in p.Devices)
            foreach (DeviceItem di in d.DeviceItems)
                if (string.Equals(di.Name, name, StringComparison.OrdinalIgnoreCase)) return d;
        return null;
    }

    static PlcSoftware GetPlc(Device d)
    {
        foreach (DeviceItem di in d.DeviceItems)
        {
            SoftwareContainer sc = null;
            try { sc = di.GetService<SoftwareContainer>(); } catch { }
            if (sc != null && sc.Software is PlcSoftware) return (PlcSoftware)sc.Software;
        }
        return null;
    }

    static void Collect(PlcBlockGroup g, List<string> names)
    {
        foreach (PlcBlock b in g.Blocks) names.Add(b.Name);
        foreach (PlcBlockUserGroup sub in g.Groups) Collect(sub, names);
    }

    static void CollectBlocks(PlcBlockGroup g, List<PlcBlock> o)
    {
        foreach (PlcBlock b in g.Blocks) o.Add(b);
        foreach (PlcBlockUserGroup sub in g.Groups) CollectBlocks(sub, o);
    }

    static void CollectSys1(PlcSystemBlockGroup g, List<string> names)
    {
        foreach (PlcBlock b in g.Blocks) names.Add(g.Name + "/" + b.Name);
        foreach (PlcSystemBlockGroup sub in g.Groups) CollectSys1(sub, names);
    }

    static void CollectSys(PlcBlockSystemGroup root, List<string> names)
    {
        foreach (PlcBlock b in root.Blocks) names.Add(root.Name + "/" + b.Name);
        foreach (PlcSystemBlockGroup sg in root.SystemBlockGroups) CollectSys1(sg, names);
    }

    static PlcBlock FindSys1(PlcSystemBlockGroup g, string name)
    {
        foreach (PlcBlock b in g.Blocks) if (b.Name == name) return b;
        foreach (PlcSystemBlockGroup sub in g.Groups) { PlcBlock r = FindSys1(sub, name); if (r != null) return r; }
        return null;
    }

    static PlcBlock FindUser(PlcBlockUserGroup g, string name)
    {
        foreach (PlcBlock b in g.Blocks) if (b.Name == name) return b;
        foreach (PlcBlockUserGroup sub in g.Groups) { PlcBlock r = FindUser(sub, name); if (r != null) return r; }
        return null;
    }

    static PlcBlock FindBlock(PlcBlockSystemGroup root, string name)
    {
        foreach (PlcBlock b in root.Blocks) if (b.Name == name) return b;
        foreach (PlcBlockUserGroup sub in root.Groups) { PlcBlock r = FindUser(sub, name); if (r != null) return r; }
        foreach (PlcSystemBlockGroup sg in root.SystemBlockGroups) { PlcBlock r = FindSys1(sg, name); if (r != null) return r; }
        return null;
    }

    static string Short(Exception e)
    {
        Exception x = e; while (x.InnerException != null) x = x.InnerException;
        string m = x.Message.Replace("\r", " ").Replace("\n", " ");
        if (m.Length > 400) m = m.Substring(0, 400);
        return x.GetType().Name + ": " + m;
    }

    static string Safe(string s)    {
        foreach (char c in Path.GetInvalidFileNameChars()) s = s.Replace(c, '_');
        return s;
    }

    static string Join(List<string> l)
    {
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < l.Count; i++) { if (i > 0) sb.Append("\",\""); sb.Append(Esc(l[i])); }
        return sb.ToString();
    }

    static void CountStates(IEnumerable<CompilerResultMessage> list, ref int err, ref int warn, int depth)
    {
        if (list == null || depth > 4) return;
        foreach (CompilerResultMessage m in list)
        {
            try
            {
                string s = m.State.ToString();
                if (string.Equals(s, "Error", StringComparison.OrdinalIgnoreCase)) err++;
                else if (string.Equals(s, "Warning", StringComparison.OrdinalIgnoreCase)) warn++;
            }
            catch { }
            try { CountStates(m.Messages, ref err, ref warn, depth + 1); } catch { }
        }
    }

    static bool TrySummary(IEnumerable<CompilerResultMessage> list, ref int err, ref int warn, int depth)
    {
        if (list == null || depth > 4) return false;
        foreach (CompilerResultMessage m in list)
        {
            string d = "";
            try { d = m.Description; } catch { }
            if (d != null)
            {
                System.Text.RegularExpressions.Match mm = System.Text.RegularExpressions.Regex.Match(d, @"Compiling finished \(errors:\s*(\d+);\s*warnings:\s*(\d+)\)");
                if (mm.Success)
                {
                    err = int.Parse(mm.Groups[1].Value);
                    warn = int.Parse(mm.Groups[2].Value);
                    return true;
                }
            }
            try { if (TrySummary(m.Messages, ref err, ref warn, depth + 1)) return true; } catch { }
        }
        return false;
    }

    static void FlatMsgs(IEnumerable<CompilerResultMessage> list, StringBuilder mb, ref int k, int depth)
    {
        if (list == null || depth > 3) return;
        foreach (CompilerResultMessage m in list)
        {
            if (k >= 30) return;
            string d = "";
            string ps = "";
            try { d = m.Description; } catch { }
            try { ps = m.Path; } catch { }
            if (k > 0) mb.Append(",");
            mb.Append("{\"p\":\"" + Esc(ps) + "\",\"s\":\"" + m.State + "\",\"d\":\"" + Esc(d) + "\"}");
            k++;
            try { FlatMsgs(m.Messages, mb, ref k, depth + 1); } catch { }
        }
    }

    static string Esc(string s)
    {
        if (s == null) return "";
        StringBuilder sb = new StringBuilder();
        foreach (char c in s)
        {
            if (c == '"' || c == '\\') sb.Append('\\').Append(c);
            else if (c == '\n') sb.Append("\\n");
            else if (c == '\r') sb.Append("\\r");
            else if (c == '\t') sb.Append("\\t");
            else if (c < ' ') sb.Append(' ');
            else if (c > 127) sb.Append("\\u" + ((int)c).ToString("x4"));
            else sb.Append(c);
        }
        return sb.ToString();
    }

    static void W(string s) { Console.Out.Write(s); Console.Out.Write("\n"); Console.Out.Flush(); }

    static string Help()
    {
        return "{\"ok\":true,\"usage\":\"tia.exe <verb> <path> [dev|arg] [dir]\",\"batch\":\"tia.exe batch \\\"verb|path|dev|dir\\\" ...\",\"verbs\":[\"doctor\",\"new\",\"devs\",\"addhmi\",\"list\",\"blocks\",\"compile\",\"export\",\"hscreens\",\"hexp\",\"himp\",\"save\",\"close\"],\"note\":\"batch reuses ONE portal instance\"}";
    }
}
