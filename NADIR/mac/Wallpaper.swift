import AppKit
import WebKit

/// The page, shown in a window between the desktop picture and the desktop icons.
final class Wallpaper: NSObject, WKScriptMessageHandler, WKNavigationDelegate, WKURLSchemeHandler {
    private let window = NSWindow(contentRect: .zero, styleMask: .borderless, backing: .buffered, defer: false)
    private var view: WKWebView!
    private var ready = false, centre = false, over = false, seen = true, lit = true
    private var last = NSPoint(x: -1, y: -1), moved = 0.0, looked = 0.0
    private var monitors: [Any] = []
    var greeting: () -> [String: Any] = { [:] } // sent whenever the page has just loaded

    override init() {
        super.init()
        let setup = WKWebViewConfiguration()
        setup.setURLSchemeHandler(self, forURLScheme: "nadir")
        setup.userContentController.add(self, name: "nadir")
        // The page talks to its desktop program the way WebView2 does on Windows; this gives it the same doorway here.
        setup.userContentController.addUserScript(WKUserScript(source: """
            window.chrome = { webview: {
              postMessage: m => webkit.messageHandlers.nadir.postMessage(m),
              addEventListener: (_, heard) => { window.fromHost = data => heard({ data }); }
            } };
            """, injectionTime: .atDocumentStart, forMainFrameOnly: true))
        view = WKWebView(frame: .zero, configuration: setup)
        view.navigationDelegate = self
        view.underPageBackgroundColor = .black
        window.contentView = view
        window.backgroundColor = .black
        window.level = NSWindow.Level(rawValue: Int(CGWindowLevelForKey(.desktopWindow)) + 1) // icons sit further up
        window.collectionBehavior = [.canJoinAllSpaces, .stationary, .ignoresCycle]
        window.ignoresMouseEvents = true
        window.isReleasedWhenClosed = false
        fit()
        window.orderFrontRegardless()
        view.load(URLRequest(url: URL(string: "nadir://local/web/index.html")!))
        // Observed, never taken: the desktop still receives both. Mouse events need no permission.
        if let m = NSEvent.addGlobalMonitorForEvents(matching: .scrollWheel, handler: { [weak self] e in self?.scrolled(e) }) { monitors.append(m) }
        if let m = NSEvent.addGlobalMonitorForEvents(matching: .leftMouseDown, handler: { [weak self] _ in
            guard let self, self.centre, self.over else { return }
            self.send(["type": "press"])
        }) { monitors.append(m) }
        for (name, on) in [(NSWorkspace.screensDidSleepNotification, false), (NSWorkspace.screensDidWakeNotification, true)] {
            NSWorkspace.shared.notificationCenter.addObserver(forName: name, object: nil, queue: .main) { [weak self] _ in self?.lit = on }
        }
        look()
        sight()
    }

    /// Cover the main display.
    func fit() {
        guard let screen = NSScreen.screens.first else { return }
        window.setFrame(screen.frame, display: true)
    }

    func send(_ message: [String: Any]) {
        guard ready, let raw = try? JSONSerialization.data(withJSONObject: message) else { return }
        view.evaluateJavaScript("fromHost(\(String(decoding: raw, as: UTF8.self)))") { _, error in
            if let error { Files.log("page: \(error.localizedDescription)") }
        }
    }

    // MARK: the page

    func userContentController(_ c: WKUserContentController, didReceive message: WKScriptMessage) {
        guard let said = message.body as? [String: Any] else { return }
        if said["ready"] != nil {
            Files.log("page ready")
            ready = true
            seen = true
            send(greeting())
            last = NSPoint(x: -1, y: -1)
        }
        if let on = said["centre"] as? Bool { centre = on }
        if let text = said["log"] { Files.log("page: \(text)") }
    }

    func webViewWebContentProcessDidTerminate(_ v: WKWebView) {
        Files.log("view ended, loading again")
        ready = false
        v.reload()
    }

    func webView(_ v: WKWebView, didFailProvisionalNavigation n: WKNavigation!, withError error: Error) { Files.log("page: \(error.localizedDescription)") }

    /// Serves web/ and data/ to the page, and nothing else.
    func webView(_ v: WKWebView, start task: WKURLSchemeTask) {
        guard let url = task.request.url else { return }
        let path = url.standardized.path, types = ["html": "text/html; charset=utf-8", "js": "text/javascript; charset=utf-8", "json": "application/json", "jpg": "image/jpeg", "png": "image/png"]
        let allowed = (path.hasPrefix("/web/") || path.hasPrefix("/data/")) && !path.contains("..")
        let type = types[url.pathExtension]
        let body = allowed && type != nil ? try? Data(contentsOf: Files.root.appendingPathComponent(String(path.dropFirst()))) : nil
        let headers = ["Content-Type": type ?? "text/plain", "Content-Length": "\(body?.count ?? 0)", "Cache-Control": "no-store"]
        task.didReceive(HTTPURLResponse(url: url, statusCode: body == nil ? 404 : 200, httpVersion: "HTTP/1.1", headerFields: headers)!)
        task.didReceive(body ?? Data())
        task.didFinish()
    }

    func webView(_ v: WKWebView, stop task: WKURLSchemeTask) {}

    // MARK: the pointer

    /// Tell the page where the pointer is, but only while nothing covers the desktop there.
    private func look() {
        let now = ProcessInfo.processInfo.systemUptime, p = NSEvent.mouseLocation
        if p != last { moved = now }
        if ready, p != last || now - looked > 0.5, let screen = NSScreen.screens.first {
            last = p
            looked = now
            let on = screen.frame.contains(p) && uncovered(CGPoint(x: p.x, y: screen.frame.maxY - p.y), screen.frame.size, windows())
            if on {
                let k = screen.backingScaleFactor // the page expects device pixels
                send(["type": "pointer", "at": [(p.x - screen.frame.minX) * k, (screen.frame.maxY - p.y) * k]])
            } else if over { send(["type": "pointer", "at": NSNull()]) }
            over = on
        }
        // Look less often while nothing happens on the desktop.
        DispatchQueue.main.asyncAfter(deadline: .now() + (over && now - moved < 2 ? 0.016 : 0.06)) { [weak self] in self?.look() }
    }

    /// Tell the page when the desktop goes out of sight, behind windows or with the display off, and when it is back.
    private func sight() {
        if ready, let size = NSScreen.screens.first?.frame.size {
            let list = lit ? windows() : nil
            var free = 0
            for row in 0..<3 {
                for column in 0..<4 {
                    let x: CGFloat = size.width * (CGFloat(column) + 0.5) / 4
                    let y: CGFloat = size.height * (CGFloat(row) + 0.5) / 3
                    if uncovered(CGPoint(x: x, y: y), size, list) { free += 1 }
                }
            }
            let now = free >= (seen ? 2 : 4) // a third of the screen counts as back; a last corner still counts as there
            if now != seen {
                seen = now
                send(["type": "seen", "on": now])
            }
        }
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.4) { [weak self] in self?.sight() }
    }

    private func windows() -> [[String: Any]]? { CGWindowListCopyWindowInfo([.optionOnScreenOnly], kCGNullWindowID) as? [[String: Any]] }

    /// True when the frontmost window at this point belongs to the desktop. Only places and levels are read, never titles.
    private func uncovered(_ p: CGPoint, _ screen: CGSize, _ list: [[String: Any]]?) -> Bool {
        guard let list else { return false }
        for w in list {
            guard let level = w[kCGWindowLayer as String] as? Int, let box = w[kCGWindowBounds as String] as? NSDictionary,
                  let r = CGRect(dictionaryRepresentation: box), r.contains(p) else { continue }
            if (w[kCGWindowAlpha as String] as? Double ?? 1) < 0.01 { continue }
            if level > 0, r.width >= screen.width, r.height >= screen.height { continue } // clear layers the system keeps over everything
            return level < 0
        }
        return true
    }

    private func scrolled(_ e: NSEvent) {
        guard centre, over, e.momentumPhase.isEmpty, e.scrollingDeltaY != 0 else { return }
        send(["type": "wheel", "by": -e.scrollingDeltaY * (e.hasPreciseScrollingDeltas ? 1 : 60)])
    }
}
