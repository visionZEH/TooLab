import AppKit
import ServiceManagement

/// Menu bar program: keeps the wallpaper on the desktop and its pictures up to date.
final class Tray: NSObject, NSApplicationDelegate, NSMenuDelegate {
    private let status = NSStatusBar.system.statusItem(withLength: NSStatusItem.squareLength)
    private let languageFile = Files.data.appendingPathComponent("language.txt")
    private var texts: [(NSMenuItem, String)] = []
    private var wall: Wallpaper!
    private var update: Updater?
    private var zh = false, asking = false
    private var english = NSMenuItem(), chinese = NSMenuItem(), login = NSMenuItem()
    private var awake: NSObjectProtocol?

    func applicationDidFinishLaunching(_ n: Notification) {
        try? FileManager.default.createDirectory(at: Files.data, withIntermediateDirectories: true)
        Files.log("started on macOS \(ProcessInfo.processInfo.operatingSystemVersionString)")
        awake = ProcessInfo.processInfo.beginActivity(options: .userInitiatedAllowingIdleSystemSleep, reason: "Keeps the satellite picture current")
        build()
        wall = Wallpaper()
        wall.greeting = { [weak self] in ["type": "language", "zh": self?.zh ?? false] }
        setLanguage((try? String(contentsOf: languageFile, encoding: .utf8))?.trimmingCharacters(in: .whitespacesAndNewlines) == "zh")
        Timer.scheduledTimer(withTimeInterval: 600, repeats: true) { [weak self] _ in self?.refresh() }
        NotificationCenter.default.addObserver(forName: NSApplication.didChangeScreenParametersNotification, object: nil, queue: .main) { [weak self] _ in self?.wall.fit() }
        NSWorkspace.shared.notificationCenter.addObserver(forName: NSWorkspace.didWakeNotification, object: nil, queue: .main) { [weak self] _ in self?.refresh() }
        if Files.placeKnown { refresh() } else { perform(#selector(locate), with: nil, afterDelay: 0) } // first run: ask before anything is looked up
    }

    func applicationWillTerminate(_ n: Notification) { update?.stop() }

    private func build() {
        status.button?.image = {
            let i = NSImage(size: NSSize(width: 18, height: 18), flipped: false) { _ in
                NSColor.black.setFill()
                NSRect(x: 2, y: 8.25, width: 14, height: 1.5).fill()
                NSRect(x: 8.25, y: 2, width: 1.5, height: 14).fill()
                return true
            }
            i.isTemplate = true // follows the menu bar's own colour
            i.accessibilityDescription = "NADIR"
            return i
        }()
        let menu = NSMenu()
        menu.delegate = self
        menu.appearance = NSAppearance(named: .darkAqua)
        @discardableResult func add(_ key: String, _ act: Selector?) -> NSMenuItem {
            let item = NSMenuItem(title: "", action: act, keyEquivalent: "")
            item.target = self
            menu.addItem(item)
            texts.append((item, key))
            return item
        }
        add("replay", #selector(replay))
        add("update", #selector(refresh))
        menu.addItem(.separator())
        let languages = NSMenu()
        english = languages.addItem(withTitle: "English", action: #selector(chooseEnglish), keyEquivalent: "")
        chinese = languages.addItem(withTitle: "中文", action: #selector(chooseChinese), keyEquivalent: "")
        for item in [english, chinese] { item.target = self }
        add("language", nil).submenu = languages
        add("locate", #selector(locate))
        login = add("startMac", #selector(switchLogin))
        add("exit", #selector(quit))
        status.menu = menu
    }

    func menuWillOpen(_ m: NSMenu) {
        english.state = zh ? .off : .on
        chinese.state = zh ? .on : .off
        login.state = SMAppService.mainApp.status == .enabled ? .on : .off
    }

    private func setLanguage(_ chinese: Bool) {
        zh = chinese
        for (item, key) in texts { item.title = Words.say("menu", key, zh) }
        try? (zh ? "zh" : "en").write(to: languageFile, atomically: true, encoding: .utf8)
        wall.send(wall.greeting())
    }

    @objc private func chooseEnglish() { setLanguage(false) }
    @objc private func chooseChinese() { setLanguage(true) }
    @objc private func replay() { wall.send(["type": "replay"]) }
    @objc private func quit() { NSApp.terminate(nil) }

    @objc private func switchLogin() {
        do {
            if SMAppService.mainApp.status == .enabled { try SMAppService.mainApp.unregister() } else { try SMAppService.mainApp.register() }
        } catch { Files.log("open at login: \(error.localizedDescription)") }
    }

    /// update.py does nothing when there is no newer picture.
    @objc private func refresh() {
        if asking || update?.running == true { return }
        update = Updater { [weak self] _ in self?.wall.send(["type": "refresh"]) }
    }

    /// Explain, ask, and let update.py look the city up on agreement.
    @objc private func locate() {
        if asking { return }
        asking = true
        let first = !Files.placeKnown, zh = zh // update.py starts with Tokyo when no place is set
        func finish(_ changed: Bool) {
            asking = false
            if !changed { return }
            update?.stop()
            refresh()
        }
        func p(_ key: String) -> String { Words.say("prompt", key, zh) }
        guard Notice.ask(p("heading"), p("body"), p("disclaimer"), yes: p("agree"), no: p(first ? "tokyo" : "cancel")) else { return finish(first) }
        func heard(_ result: String) {
            if result == "set" { return finish(true) }
            _ = Notice.ask(Words.say("result", first ? "showingTokyo" : "kept", zh), Words.say("result", result == "outside" ? "outside" : "failed", zh), "", yes: Words.say("result", "ok", zh))
            finish(first)
        }
        if Updater(["--locate"], done: heard) == nil { heard("failed") }
    }
}

let app = NSApplication.shared
if NSRunningApplication.runningApplications(withBundleIdentifier: Bundle.main.bundleIdentifier ?? "").count > 1 { exit(0) }
let tray = Tray()
app.delegate = tray
app.setActivationPolicy(.accessory)
app.run()
