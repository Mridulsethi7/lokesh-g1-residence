// Claude <-> Revit bridge.
// Loaded once by Revit. Listens on 127.0.0.1:48884 for one-line JSON commands,
// runs them inside Revit's API context (ExternalEvent) by hot-loading
// ClaudeRevitWorker.dll from disk on every command, so the worker can be
// rebuilt without restarting Revit.
using System;
using System.Collections.Concurrent;
using System.IO;
using System.Net;
using System.Net.Sockets;
using System.Reflection;
using System.Text;
using System.Threading;
using Autodesk.Revit.Attributes;
using Autodesk.Revit.UI;

namespace ClaudeRevitBridge
{
    public class Job
    {
        public string Request;
        public string Response;
        public ManualResetEventSlim Done = new ManualResetEventSlim(false);
    }

    public class Handler : IExternalEventHandler
    {
        public static ConcurrentQueue<Job> Queue = new ConcurrentQueue<Job>();
        public static string WorkerPath;

        public void Execute(UIApplication app)
        {
            while (Queue.TryDequeue(out var job))
            {
                try
                {
                    var bytes = File.ReadAllBytes(WorkerPath);
                    var asm = Assembly.Load(bytes); // fresh load context every time => hot reload
                    var t = asm.GetType("ClaudeRevitWorker.Commands", true);
                    var m = t.GetMethod("Run", BindingFlags.Public | BindingFlags.Static);
                    job.Response = (string)m.Invoke(null, new object[] { app, job.Request });
                }
                catch (Exception ex)
                {
                    var e = ex is TargetInvocationException && ex.InnerException != null ? ex.InnerException : ex;
                    job.Response = "{\"ok\":false,\"error\":" + Quote(e.GetType().Name + ": " + e.Message + "\n" + e.StackTrace) + "}";
                }
                job.Done.Set();
            }
        }

        public string GetName() => "Claude Revit Bridge";

        public static string Quote(string s)
        {
            var sb = new StringBuilder("\"");
            foreach (var c in s ?? "")
            {
                if (c == '"' || c == '\\') sb.Append('\\').Append(c);
                else if (c == '\n') sb.Append("\\n");
                else if (c == '\r') { }
                else if (c < 32) sb.Append(' ');
                else sb.Append(c);
            }
            return sb.Append('"').ToString();
        }
    }

    [Transaction(TransactionMode.Manual)]
    public class App : IExternalApplication
    {
        ExternalEvent _ev;
        Thread _thread;
        volatile bool _stop;

        public Result OnStartup(UIControlledApplication app)
        {
            var dir = Path.GetDirectoryName(typeof(App).Assembly.Location);
            Handler.WorkerPath = Path.Combine(dir, "ClaudeRevitWorker.dll");
            _ev = ExternalEvent.Create(new Handler());
            _thread = new Thread(Listen) { IsBackground = true, Name = "ClaudeRevitBridge" };
            _thread.Start();
            return Result.Succeeded;
        }

        public Result OnShutdown(UIControlledApplication app)
        {
            _stop = true;
            return Result.Succeeded;
        }

        void Listen()
        {
            var l = new TcpListener(IPAddress.Loopback, 48884);
            l.Start();
            while (!_stop)
            {
                try
                {
                    using var c = l.AcceptTcpClient();
                    using var s = c.GetStream();
                    var r = new StreamReader(s, new UTF8Encoding(false));
                    var line = r.ReadLine();
                    if (string.IsNullOrWhiteSpace(line)) continue;
                    var job = new Job { Request = line };
                    Handler.Queue.Enqueue(job);
                    _ev.Raise();
                    string resp = job.Done.Wait(TimeSpan.FromMinutes(20)) ? job.Response
                        : "{\"ok\":false,\"error\":\"timeout waiting for Revit (is a dialog open?)\"}";
                    var w = new StreamWriter(s, new UTF8Encoding(false));
                    w.Write(resp + "\n");
                    w.Flush();
                }
                catch { Thread.Sleep(200); }
            }
        }
    }
}
