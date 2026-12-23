import AppKit

/// The folder that holds web/, update.py and text.json, shared with the Windows program.
enum Files {
    static let root: URL = {
        var folder = Bundle.main.bundleURL
        while folder.path != "/" {
            folder.deleteLastPathComponent()
            if FileManager.default.fileExists(atPath: folder.appendingPathComponent("web/index.html").path) { return folder }
        }
        fatalError("web/index.html not found")
    }()
    static let data = root.appendingPathComponent("data")
    static var placeKnown: Bool { FileManager.default.fileExists(atPath: data.appendingPathComponent("place.json").path) }

    static func log(_ line: String) {
        let file = data.appendingPathComponent("host.log"), stamp = DateFormatter()
        stamp.dateFormat = "MM-dd HH:mm:ss"
        if let size = try? FileManager.default.attributesOfItem(atPath: file.path)[.size] as? Int, size > 200_000 { try? FileManager.default.removeItem(at: file) }
        if !FileManager.default.fileExists(atPath: file.path) { FileManager.default.createFile(atPath: file.path, contents: nil) }
        guard let out = try? FileHandle(forWritingTo: file) else { return }
        out.seekToEndOfFile()
        out.write(Data("\(stamp.string(from: Date())) \(line)\n".utf8))
        out.closeFile()
    }
}

/// All wording, shared with the Windows program.
enum Words {
    private static let all: [String: [String: [String]]] = {
        guard let raw = try? Data(contentsOf: Files.root.appendingPathComponent("text.json")),
              let read = try? JSONDecoder().decode([String: [String: [String]]].self, from: raw) else { fatalError("text.json cannot be read") }
        return read
    }()
    static func say(_ group: String, _ key: String, _ zh: Bool) -> String { all[group]?[key]?[zh ? 1 : 0] ?? key }
}

/// update.py, run in the background. `done` receives what it printed, on the main thread.
final class Updater {
    private let process = Process()
    var running: Bool { process.isRunning }

    init?(_ options: [String] = [], done: @escaping (String) -> Void) {
        process.executableURL = Files.root.appendingPathComponent(".venv/bin/python3")
        process.arguments = ["-X", "utf8", "update.py"] + options
        process.currentDirectoryURL = Files.root
        process.qualityOfService = .utility
        let out = Pipe(), errors = Pipe()
        process.standardOutput = out
        process.standardError = errors
        do { try process.run() } catch {
            Files.log("update.py: \(error.localizedDescription)")
            return nil
        }
        let read = DispatchGroup()
        var said = "", wrong = ""
        func collect(_ pipe: Pipe, _ keep: @escaping (String) -> Void) {
            DispatchQueue.global(qos: .utility).async(group: read) {
                let text = String(decoding: pipe.fileHandleForReading.readDataToEndOfFile(), as: UTF8.self).trimmingCharacters(in: .whitespacesAndNewlines)
                DispatchQueue.main.sync { keep(text) }
            }
        }
        collect(out) { said = $0 }
        collect(errors) { wrong = $0 }
        read.notify(queue: .main) {
            for text in [said, wrong] where !text.isEmpty { Files.log(text) }
            done(said)
        }
    }

    func stop() {
        guard process.isRunning else { return }
        process.terminate()
        process.waitUntilExit()
    }
}
