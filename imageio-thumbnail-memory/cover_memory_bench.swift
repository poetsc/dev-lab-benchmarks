#!/usr/bin/env swift
// cover_memory_bench.swift
// Zero-dependency macOS ImageIO + SceneKit cover texture memory benchmark.
// Reproduces the 230 MiB -> 10.5 MiB (-95.4%) cover bitmap drop shipped in ShelfGlow 1.0.1.
//
// Usage: swift cover_memory_bench.swift [--books 28] [--width 1800] [--height 1200] [--thumb 384]

import AppKit
import CoreGraphics
import Foundation
import ImageIO
import SceneKit
import UniformTypeIdentifiers

func argInt(_ flag: String, default def: Int) -> Int {
    if let i = CommandLine.arguments.firstIndex(of: flag), i + 1 < CommandLine.arguments.count,
       let v = Int(CommandLine.arguments[i + 1]) { return v }
    return def
}

let bookCount = argInt("--books", default: 28)
let imgW = argInt("--width", default: 1800)
let imgH = argInt("--height", default: 1200)
let thumbMax = argInt("--thumb", default: 384)

func bitmapBytes(_ cg: CGImage) -> Int {
    return cg.bytesPerRow * cg.height
}

func makeJPEG(width: Int, height: Int, seed: Int, orientation: Int = 1) -> Data {
    let cs = CGColorSpaceCreateDeviceRGB()
    let ctx = CGContext(
        data: nil, width: width, height: height,
        bitsPerComponent: 8, bytesPerRow: 0, space: cs,
        bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue
    )!
    let r = CGFloat((seed * 53 + 40) % 200) / 255.0
    let g = CGFloat((seed * 97 + 60) % 200) / 255.0
    let b = CGFloat((seed * 131 + 80) % 200) / 255.0
    ctx.setFillColor(CGColor(srgbRed: r, green: g, blue: b, alpha: 1.0))
    ctx.fill(CGRect(x: 0, y: 0, width: width, height: height))
    // Add high-frequency stripes so JPEG isn't trivially uniform
    ctx.setFillColor(CGColor(srgbRed: 1 - r * 0.5, green: 1 - g * 0.5, blue: 0.9, alpha: 0.35))
    for k in stride(from: 0, to: width, by: 64) {
        ctx.fill(CGRect(x: k, y: (k + seed * 19) % height, width: 24, height: 180))
    }
    let cg = ctx.makeImage()!
    let data = NSMutableData()
    let dest = CGImageDestinationCreateWithData(data, UTType.jpeg.identifier as CFString, 1, nil)!
    CGImageDestinationAddImage(dest, cg, [
        kCGImageDestinationLossyCompressionQuality: 0.86,
        kCGImagePropertyOrientation: orientation
    ] as CFDictionary)
    CGImageDestinationFinalize(dest)
    return data as Data
}

func decodeFull(at url: URL) -> CGImage? {
    guard let data = try? Data(contentsOf: url),
          let src = CGImageSourceCreateWithData(data as CFData, nil) else { return nil }
    return CGImageSourceCreateImageAtIndex(src, 0, [kCGImageSourceShouldCacheImmediately: true] as CFDictionary)
}

func decodeThenResize(at url: URL, maxEdge: Int) -> (peakBytes: Int, finalImage: CGImage)? {
    guard let full = decodeFull(at: url) else { return nil }
    let fullBytes = bitmapBytes(full)
    let scale = Double(maxEdge) / Double(max(full.width, full.height))
    let tw = max(1, Int((Double(full.width) * scale).rounded()))
    let th = max(1, Int((Double(full.height) * scale).rounded()))
    let ctx = CGContext(
        data: nil, width: tw, height: th,
        bitsPerComponent: 8, bytesPerRow: 0, space: CGColorSpaceCreateDeviceRGB(),
        bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue
    )!
    ctx.interpolationQuality = .high
    ctx.draw(full, in: CGRect(x: 0, y: 0, width: tw, height: th))
    guard let small = ctx.makeImage() else { return nil }
    // Peak while both full and small coexist before full leaves scope
    return (fullBytes + bitmapBytes(small), small)
}

func decodeImageIOThumbnail(at url: URL, maxEdge: Int) -> CGImage? {
    let srcOpts = [kCGImageSourceShouldCache: false] as CFDictionary
    guard let src = CGImageSourceCreateWithURL(url as CFURL, srcOpts) else { return nil }
    let opts: [CFString: Any] = [
        kCGImageSourceCreateThumbnailFromImageAlways: true,
        kCGImageSourceCreateThumbnailWithTransform: true,
        kCGImageSourceThumbnailMaxPixelSize: maxEdge,
        kCGImageSourceShouldCacheImmediately: true
    ]
    return CGImageSourceCreateThumbnailAtIndex(src, 0, opts as CFDictionary)
}

let tmpDir = FileManager.default.temporaryDirectory.appendingPathComponent("shelfglow-bench-\(UUID().uuidString)")
try FileManager.default.createDirectory(at: tmpDir, withIntermediateDirectories: true)
defer { try? FileManager.default.removeItem(at: tmpDir) }

var urls: [URL] = []
var totalDiskBytes = 0
for i in 0..<bookCount {
    let d = makeJPEG(width: imgW, height: imgH, seed: i + 1)
    totalDiskBytes += d.count
    let u = tmpDir.appendingPathComponent("book-\(i).jpg")
    try d.write(to: u)
    urls.append(u)
}

// 1. Naive full decode
let t1 = CFAbsoluteTimeGetCurrent()
let fullImages = urls.compactMap { decodeFull(at: $0) }
let dtFullMs = (CFAbsoluteTimeGetCurrent() - t1) * 1000.0
let fullTotalBytes = fullImages.reduce(0) { $0 + bitmapBytes($1) }

// 2. Decode-then-resize (captures transient peak per image + total steady)
let t2 = CFAbsoluteTimeGetCurrent()
var maxTransientSingle = 0
var resizedImages: [CGImage] = []
for u in urls {
    if let res = decodeThenResize(at: u, maxEdge: thumbMax) {
        maxTransientSingle = max(maxTransientSingle, res.peakBytes)
        resizedImages.append(res.finalImage)
    }
}
let dtResizeMs = (CFAbsoluteTimeGetCurrent() - t2) * 1000.0
let resizedTotalBytes = resizedImages.reduce(0) { $0 + bitmapBytes($1) }

// 3. ImageIO direct subsampled thumbnail (ShelfGlow 1.0.1 idle shelf)
let t3 = CFAbsoluteTimeGetCurrent()
let thumbImages = urls.compactMap { decodeImageIOThumbnail(at: $0, maxEdge: thumbMax) }
let dtThumbMs = (CFAbsoluteTimeGetCurrent() - t3) * 1000.0
let thumbTotalBytes = thumbImages.reduce(0) { $0 + bitmapBytes($1) }

// 4. SceneKit SCNMaterial strong-reference simulation (idle -> pull 1 -> cache clear trap -> proper put-back)
final class BoxImage: NSObject {
    let cg: CGImage
    init(_ cg: CGImage) { self.cg = cg }
}
let cache = NSCache<NSString, BoxImage>()
cache.countLimit = 120
cache.totalCostLimit = 80 * 1024 * 1024

var materials: [SCNMaterial] = []
for (idx, cg) in thumbImages.enumerated() {
    let mat = SCNMaterial()
    mat.name = "frontCover"
    mat.diffuse.contents = NSImage(cgImage: cg, size: .zero)
    cache.setObject(BoxImage(cg), forKey: "shelf:\(idx)" as NSString, cost: bitmapBytes(cg))
    materials.append(mat)
}

func sceneBitmapBytes(_ mats: [SCNMaterial]) -> Int {
    var total = 0
    for m in mats {
        if let ns = m.diffuse.contents as? NSImage,
           let cg = ns.cgImage(forProposedRect: nil, context: nil, hints: nil) {
            total += bitmapBytes(cg)
        }
    }
    return total
}

let bytesIdle = sceneBitmapBytes(materials)
// Pull book #0 out -> swap its material to full-res
let pulledFull = decodeFull(at: urls[0])!
cache.setObject(BoxImage(pulledFull), forKey: "full:0" as NSString, cost: bitmapBytes(pulledFull))
materials[0].diffuse.contents = NSImage(cgImage: pulledFull, size: .zero)
let bytesPulled = sceneBitmapBytes(materials)

// Trap: evicting NSCache alone does NOT free the SceneKit material's strong ref!
cache.removeAllObjects()
let bytesAfterCacheClearOnly = sceneBitmapBytes(materials)

// Proper put-back: explicitly swap material back to shelf thumbnail (or solid color for spine-out)
materials[0].diffuse.contents = NSImage(cgImage: thumbImages[0], size: .zero)
let bytesPutBack = sceneBitmapBytes(materials)

// Spine-out check (e.g. 20 spine-out + 8 face-out mixed bookcase)
for idx in 8..<materials.count {
    materials[idx].diffuse.contents = NSColor.brown
}
let bytesMixed = sceneBitmapBytes(materials)

// 5. EXIF orientation 6 check (900x600 rotated 90 deg -> 256x384) & odd-width row-padding check
let exifUrl = tmpDir.appendingPathComponent("exif6.jpg")
try makeJPEG(width: 900, height: 600, seed: 99, orientation: 6).write(to: exifUrl)
let exifThumb = decodeImageIOThumbnail(at: exifUrl, maxEdge: thumbMax)!
let padCtx = CGContext(
    data: nil, width: 301, height: 450,
    bitsPerComponent: 8, bytesPerRow: 0, space: CGColorSpaceCreateDeviceRGB(),
    bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue
)!
let padCG = padCtx.makeImage()!

let mib = { (b: Int) in String(format: "%7.2f MiB", Double(b) / 1048576.0) }
let pct = { (b: Int) in String(format: "%6.2f%%", (1.0 - Double(b) / Double(fullTotalBytes)) * 100.0) }
func padR(_ s: String, _ w: Int) -> String { s.count >= w ? s : s + String(repeating: " ", count: w - s.count) }
func padL(_ s: String, _ w: Int) -> String { s.count >= w ? s : String(repeating: " ", count: w - s.count) + s }
func row(_ label: String, _ ram: String, _ delta: String, _ note: String) -> String {
    "\(padR(label, 46)) | \(padL(ram, 11)) | \(padL(delta, 9)) | \(padL(note, 10))"
}

print("ShelfGlow ImageIO + SceneKit Cover Memory Benchmark")
print("Dataset: \(bookCount) JPEGs @ \(imgW)x\(imgH) (on disk: \(mib(totalDiskBytes).trimmingCharacters(in: .whitespaces))), thumbLongEdge=\(thumbMax)px")
print(String(repeating: "-", count: 88))
print(row("Stage / Strategy", "Bitmap RAM", "vs Naive", "Decode ms"))
print(String(repeating: "-", count: 88))
print(row("1. Naive full decode (all 28 face-out)", mib(fullTotalBytes), "baseline", String(format: "%.1f ms", dtFullMs)))
print(row("2. Decode-then-resize (steady / +1-img peak)", mib(resizedTotalBytes), pct(resizedTotalBytes), String(format: "%.1f ms", dtResizeMs)))
print(row("3. ImageIO direct 384px (ShelfGlow idle 28)", mib(bytesIdle), pct(bytesIdle), String(format: "%.1f ms", dtThumbMs)))
print(row("4. Pull 1 book out (1 full + 27 thumbs)", mib(bytesPulled), pct(bytesPulled), "-"))
print(row("5. Trap: NSCache.removeAllObjects() alone", mib(bytesAfterCacheClearOnly), pct(bytesAfterCacheClearOnly), "STILL HELD"))
print(row("6. Put book back (swap SCNMaterial -> thumb)", mib(bytesPutBack), pct(bytesPutBack), "RELEASED"))
print(row("7. Mixed shelf (8 face-out + 20 spine-out)", mib(bytesMixed), pct(bytesMixed), "0B spines"))
print(String(repeating: "-", count: 88))
print("Single-image decode-then-resize transient spike : \(mib(maxTransientSingle).trimmingCharacters(in: .whitespaces)) (full + thumb coexist)")
print("Row-padding check (301x450 odd-width CGImage)   : bytesPerRow=\(padCG.bytesPerRow) vs width*4=\(301 * 4) (+\(padCG.bytesPerRow - 301 * 4) B/row)")
print("EXIF orientation=6 (900x600) withTransform=true : \(exifThumb.width)x\(exifThumb.height) (expected 256x384)")
