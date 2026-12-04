// frames2mp4.swift — PNG frames → an H.264 .mp4, with the system's own AVFoundation.
//
//     swift tools/frames2mp4.swift <frames dir> <out.mp4> <fps> <bits per second>
//
// tools/demo.py records the front page's top video as numbered PNGs (0000.png, 0001.png …) and
// calls this to join them. AVFoundation is on every Mac, so nothing is downloaded or installed; the
// Playwright build of ffmpeg can only write WebM, and H.264 in .mp4 is what every browser plays.
import AVFoundation
import AppKit

let a = CommandLine.arguments
guard a.count == 5, let fps = Int32(a[3]), let bps = Int(a[4]) else {
    FileHandle.standardError.write("usage: frames2mp4.swift <frames dir> <out.mp4> <fps> <bits per second>\n".data(using: .utf8)!)
    exit(2)
}
let dir = URL(fileURLWithPath: a[1]), out = URL(fileURLWithPath: a[2])
let names = try FileManager.default.contentsOfDirectory(atPath: dir.path).filter { $0.hasSuffix(".png") }.sorted()
guard let first = NSImage(contentsOf: dir.appendingPathComponent(names[0]))?
        .cgImage(forProposedRect: nil, context: nil, hints: nil) else { exit(1) }
let w = first.width, h = first.height
try? FileManager.default.removeItem(at: out)
let writer = try AVAssetWriter(outputURL: out, fileType: .mp4)
let input = AVAssetWriterInput(mediaType: .video, outputSettings: [
    AVVideoCodecKey: AVVideoCodecType.h264, AVVideoWidthKey: w, AVVideoHeightKey: h,
    AVVideoCompressionPropertiesKey: [AVVideoAverageBitRateKey: bps,
                                      AVVideoProfileLevelKey: AVVideoProfileLevelH264HighAutoLevel,
                                      AVVideoMaxKeyFrameIntervalKey: Int(fps) * 2]])
let adaptor = AVAssetWriterInputPixelBufferAdaptor(assetWriterInput: input, sourcePixelBufferAttributes: [
    kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32ARGB, kCVPixelBufferWidthKey as String: w,
    kCVPixelBufferHeightKey as String: h])
writer.add(input)
writer.startWriting(); writer.startSession(atSourceTime: .zero)
for (i, n) in names.enumerated() {
    guard let img = NSImage(contentsOf: dir.appendingPathComponent(n))?
            .cgImage(forProposedRect: nil, context: nil, hints: nil) else { exit(1) }
    while !input.isReadyForMoreMediaData { usleep(2000) }
    var pb: CVPixelBuffer?
    CVPixelBufferPoolCreatePixelBuffer(nil, adaptor.pixelBufferPool!, &pb)
    CVPixelBufferLockBaseAddress(pb!, [])
    let ctx = CGContext(data: CVPixelBufferGetBaseAddress(pb!), width: w, height: h, bitsPerComponent: 8,
                        bytesPerRow: CVPixelBufferGetBytesPerRow(pb!), space: CGColorSpace(name: CGColorSpace.sRGB)!,
                        bitmapInfo: CGImageAlphaInfo.noneSkipFirst.rawValue)!
    ctx.draw(img, in: CGRect(x: 0, y: 0, width: w, height: h))
    CVPixelBufferUnlockBaseAddress(pb!, [])
    adaptor.append(pb!, withPresentationTime: CMTime(value: CMTimeValue(i), timescale: fps))
}
input.markAsFinished()
let done = DispatchSemaphore(value: 0)
writer.finishWriting { done.signal() }
done.wait()
if writer.status != .completed { print(writer.error ?? "failed"); exit(1) }
print("\(out.lastPathComponent): \(names.count) frames, \(w)×\(h)")
