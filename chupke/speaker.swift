// Keeps this Mac's speech voices loaded. One JSON request per line on stdin, one JSON reply per line on stdout.
// {"voice":"Rishi","text":"...","rate":1.0,"out":"/path.f32"}  ->  {"ok":true,"rate":22050,"frames":12345}
import AVFoundation

let speaker = AVSpeechSynthesizer()
let voices = AVSpeechSynthesisVoice.speechVoices()
func reply(_ d: [String: Any]) {
  FileHandle.standardOutput.write(try! JSONSerialization.data(withJSONObject: d)); FileHandle.standardOutput.write("\n".data(using: .utf8)!)
}
while let line = readLine() {
  guard let q = try? JSONSerialization.jsonObject(with: Data(line.utf8)) as? [String: Any],
        let name = q["voice"] as? String, let text = q["text"] as? String, let out = q["out"] as? String,
        let voice = voices.first(where: { $0.name.hasPrefix(name) && $0.language.hasSuffix("IN") }) else { reply(["ok": false]); continue }
  let u = AVSpeechUtterance(string: text)
  u.voice = voice
  u.rate = min(AVSpeechUtteranceMaximumSpeechRate, AVSpeechUtteranceDefaultSpeechRate * Float((q["rate"] as? Double) ?? 1))
  var samples = [Float](), hz = 22050.0, last = Date(), ended = false
  speaker.write(u) { b in
    guard let p = b as? AVAudioPCMBuffer else { return }
    last = Date(); hz = p.format.sampleRate
    let n = Int(p.frameLength)
    if n == 0 { ended = true; return }
    if let f = p.floatChannelData { samples += UnsafeBufferPointer(start: f[0], count: n) }
    else if let i = p.int16ChannelData { samples += UnsafeBufferPointer(start: i[0], count: n).map { Float($0) / 32768 } }
  }
  let limit = Date().addingTimeInterval(20)
  // Some voices send an empty buffer early, so wait until nothing new has come for a moment.
  while Date() < limit && !(ended && Date().timeIntervalSince(last) > 0.12) && !(samples.count > 0 && Date().timeIntervalSince(last) > 0.6) {
    RunLoop.main.run(until: Date().addingTimeInterval(0.01))
  }
  samples.withUnsafeBufferPointer { try? Data(buffer: $0).write(to: URL(fileURLWithPath: out)) }
  reply(["ok": samples.count > 0, "rate": hz, "frames": samples.count])
}
