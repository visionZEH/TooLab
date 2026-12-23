import AppKit

/// A flat window without a frame, in the look of the wallpaper: heading, text, small print below a line, and one or two answers.
final class Notice: NSWindow {
    override var canBecomeKey: Bool { true }

    /// True when the first answer was chosen.
    static func ask(_ heading: String, _ body: String, _ small: String, yes: String, no: String? = nil) -> Bool {
        let page = Page(heading, body, small, yes, no)
        let w = Notice(contentRect: page.frame, styleMask: .borderless, backing: .buffered, defer: false)
        w.title = "NADIR"
        w.contentView = page
        w.backgroundColor = .black
        w.level = .floating
        w.isMovableByWindowBackground = true
        w.isReleasedWhenClosed = false
        w.center()
        NSApp.activate(ignoringOtherApps: true)
        w.makeKeyAndOrderFront(nil)
        w.makeFirstResponder(page.safe) // agreeing takes a deliberate step
        let agreed = NSApp.runModal(for: w) == .OK
        w.orderOut(nil)
        return agreed
    }

    private static func type(_ size: CGFloat) -> NSFont { .monospacedSystemFont(ofSize: size, weight: .regular) }

    private final class Page: NSView {
        let marks: [(NSAttributedString, NSRect)]
        let line: CGFloat, ruled: Bool
        private(set) var safe: Answer!
        override var isFlipped: Bool { true }

        init(_ heading: String, _ body: String, _ small: String, _ yes: String, _ no: String?) {
            let left: CGFloat = 40, wide: CGFloat = 520
            var y: CGFloat = 84, placed: [(NSAttributedString, NSRect)] = [(Page.styled("N A D I R", 10), NSRect(x: 68, y: 37, width: 200, height: 16))]
            func place(_ text: String, _ size: CGFloat, _ gap: CGFloat) {
                let s = Page.styled(text, size), h = text.isEmpty ? 0 : ceil(s.boundingRect(with: NSSize(width: wide, height: 10_000), options: [.usesLineFragmentOrigin, .usesFontLeading]).height)
                placed.append((s, NSRect(x: left, y: y, width: wide, height: h)))
                y += h + gap
            }
            place(heading, 17, 20)
            place(body, 12, 26)
            line = y
            ruled = !small.isEmpty
            if ruled { y += 18 }
            place(small, 10.5, 30)
            marks = placed
            super.init(frame: NSRect(x: 0, y: 0, width: wide + left * 2, height: y + 62))
            var right = left + wide
            for (text, result) in [(yes, NSApplication.ModalResponse.OK), (no, .cancel)] {
                guard let text else { continue }
                let b = Answer(text, result, Notice.type(12))
                right -= b.frame.width
                b.setFrameOrigin(NSPoint(x: right, y: y))
                right -= 32
                addSubview(b)
                safe = b
            }
            safe.keyEquivalent = "\u{1b}"
        }

        required init?(coder: NSCoder) { fatalError() }

        static func styled(_ s: String, _ size: CGFloat) -> NSAttributedString { NSAttributedString(string: s, attributes: [.font: Notice.type(size), .foregroundColor: NSColor.white]) }

        override func draw(_ dirty: NSRect) {
            NSColor.black.setFill()
            bounds.fill()
            NSColor.red.setFill()
            NSRect(x: 40, y: 44, width: 17, height: 2).fill()
            NSRect(x: 47.5, y: 36.5, width: 2, height: 17).fill()
            if ruled {
                NSColor.white.setFill()
                NSRect(x: 40, y: line, width: bounds.width - 80, height: 1).fill()
                NSColor.red.setFill()
                NSRect(x: 40, y: line, width: 40, height: 1).fill()
            }
            for (text, r) in marks { text.draw(with: r, options: [.usesLineFragmentOrigin, .usesFontLeading]) }
        }
    }

    /// Plain text over a hairline, red while pointed at or focused.
    fileprivate final class Answer: NSButton {
        private var result = NSApplication.ModalResponse.cancel, over = false
        override var isFlipped: Bool { true }
        override var acceptsFirstResponder: Bool { true }
        override var canBecomeKeyView: Bool { true }

        convenience init(_ text: String, _ result: NSApplication.ModalResponse, _ font: NSFont) {
            self.init(frame: .zero)
            self.result = result
            self.font = font
            title = text
            isBordered = false
            focusRingType = .none
            setFrameSize(NSSize(width: ceil((text as NSString).size(withAttributes: [.font: font]).width) + 4, height: 28))
            target = self
            action = #selector(chosen)
            addTrackingArea(NSTrackingArea(rect: bounds, options: [.mouseEnteredAndExited, .activeAlways], owner: self))
        }

        @objc private func chosen() { NSApp.stopModal(withCode: result) }
        override func mouseEntered(with e: NSEvent) { over = true; needsDisplay = true }
        override func mouseExited(with e: NSEvent) { over = false; needsDisplay = true }
        override func becomeFirstResponder() -> Bool { needsDisplay = true; return super.becomeFirstResponder() }
        override func resignFirstResponder() -> Bool { needsDisplay = true; return super.resignFirstResponder() }
        override func draw(_ dirty: NSRect) {
            (title as NSString).draw(at: NSPoint(x: 2, y: 0), withAttributes: [.font: font!, .foregroundColor: NSColor.white])
            let on = over || window?.firstResponder === self
            (on ? NSColor.red : NSColor.white).setFill()
            NSRect(x: 0, y: bounds.height - (on ? 3 : 1), width: bounds.width, height: on ? 3 : 1).fill()
        }
    }
}
