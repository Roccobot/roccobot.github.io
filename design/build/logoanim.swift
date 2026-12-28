// Draws the animated logo (sign and ROCCOBOT in giant letters) from the paths of
// assets/letters/roccobot-lockup-dark.svg and encodes it with its alpha channel.
// Four versions: dark, light, dark-playful, light-playful. In the playful one a bristle brush writes the
// sign, the name starts at once and slows down for longer, and the T and the R arrive crooked.
//   logo <svg> <version> export <dir>   ProRes 4444, HEVC with alpha (.mp4) and the PNG frames, 1024 px wide
//   logo <svg> <version> preview <dir> <frames>  |  compare <video> <frames>  |  check
// Run it through build/logoanim.sh, which also makes the animated WebP and the still.
// Author: Rocco Casadei, a.k.a. Roccobot
import AVFoundation
import CoreGraphics
import Foundation
import ImageIO
import VideoToolbox

let W = 3840, H = 900, FPS = 60
let playful = CommandLine.arguments[2].hasSuffix("-playful"), FRAMES = playful ? 369 : 300
let S = 1.5                       // final size: pixels per unit of the drawing
let SHUTTER = playful ? 1.5 : 2.5  // motion blur: frames the shutter stays open (1/40 s, 1/24 s)
let SUB = 96                      // samples of the open shutter
let srgb = CGColorSpace(name: CGColorSpace.sRGB)!

// ---- SVG paths
func parse(_ d: String) -> CGPath {
  let p = CGMutablePath()
  let re = try! NSRegularExpression(pattern: "[A-Za-z]|-?\\d*\\.?\\d+")
  let t = re.matches(in: d, range: NSRange(d.startIndex..., in: d)).map { String(d[Range($0.range, in: d)!]) }
  var i = 0, c = "", q = CGPoint.zero
  func n() -> Double { i += 1; return Double(t[i - 1])! }
  while i < t.count {
    if t[i].first!.isLetter { c = t[i]; i += 1 }
    switch c {
    case "M": q = CGPoint(x: n(), y: n()); p.move(to: q); c = "L"
    case "L": q = CGPoint(x: n(), y: n()); p.addLine(to: q)
    case "H": q.x = n(); p.addLine(to: q)
    case "V": q.y = n(); p.addLine(to: q)
    case "C":
      let a = CGPoint(x: n(), y: n()), b = CGPoint(x: n(), y: n()); q = CGPoint(x: n(), y: n())
      p.addCurve(to: q, control1: a, control2: b)
    case "A":                     // circles only
      let r = n(); _ = n(); _ = n(); let large = n() == 1, sweep = n() == 1
      let e = CGPoint(x: n(), y: n())
      let dx = e.x - q.x, dy = e.y - q.y, l = hypot(dx, dy), R = max(r, l / 2)
      let k = sqrt(max(0, R * R - l * l / 4)) * (large == sweep ? -1 : 1)
      let o = CGPoint(x: (q.x + e.x) / 2 - dy / l * k, y: (q.y + e.y) / 2 + dx / l * k)
      p.addArc(center: o, radius: R, startAngle: atan2(q.y - o.y, q.x - o.x),
               endAngle: atan2(e.y - o.y, e.x - o.x), clockwise: !sweep)
      q = e
    case "Z": p.closeSubpath(); q = p.currentPoint
    default: fatalError(c)
    }
  }
  return p
}
func color(_ s: String) -> CGColor {
  let v = Int(s.dropFirst(), radix: 16)!
  return CGColor(colorSpace: srgb, components: [16, 8, 0].map { CGFloat(v >> $0 & 255) / 255 } + [1])!
}
// on white: the dark letters, coral and petrol of roccobot-lockup.svg; the sign and the second O stay turquoise
let light = ["#e9fff8": "#0b2420", "#ff6c57": "#ff5f4a", "#1d8a92": "#00727b"]
let onWhite = CommandLine.arguments[2].hasPrefix("light")
let svg = try! String(contentsOfFile: CommandLine.arguments[1], encoding: .utf8)
let shapes: [(CGColor, CGPath)] = try! NSRegularExpression(pattern: "<path[^>]*?fill=\"(#\\w+)\"[^>]*? d=\"([^\"]+)\"")
  .matches(in: svg, range: NSRange(svg.startIndex..., in: svg))
  .map { m in let c = String(svg[Range(m.range(at: 1), in: svg)!]); return (color(onWhite ? light[c] ?? c : c), parse(String(svg[Range(m.range(at: 2), in: svg)!]))) }
let sign = shapes[0], name = Array(shapes[1...])
let box = sign.1.boundingBoxOfPath            // -372.15 ... -52
precondition(shapes.count == 9 && abs(box.minX + 372.15) < 0.01)

// ---- the five strokes of the sign, in writing order: centre lines, revealed by a round pen
typealias P = CGPoint
func smooth(_ k: [P]) -> [P] {               // Catmull-Rom, sampled
  var o: [P] = []
  for i in 0..<(k.count - 1) {
    let a = k[max(0, i - 1)], b = k[i], c = k[i + 1], d = k[min(k.count - 1, i + 2)]
    for j in 0..<24 {
      let t = Double(j) / 24, t2 = t * t, t3 = t2 * t
      func f(_ a: Double, _ b: Double, _ c: Double, _ d: Double) -> Double {
        0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t2 + (3 * b - a - 3 * c + d) * t3) }
      o.append(P(x: f(a.x, b.x, c.x, d.x), y: f(a.y, b.y, c.y, d.y)))
    }
  }
  return o + [k.last!]
}
func inset(_ e: [P], _ d: Double) -> [P] {   // an edge moved sideways by d
  e.indices.map { i in
    let a = e[max(0, i - 1)], b = e[min(e.count - 1, i + 1)], l = hypot(b.x - a.x, b.y - a.y)
    return P(x: e[i].x + (b.y - a.y) / l * d, y: e[i].y - (b.x - a.x) / l * d) }
}
// the least bent line close to the points: a few rounds of averaging, ends fixed
func relax(_ l: [P], _ rounds: Int) -> [P] {
  var o = l
  for _ in 0..<rounds { var q = o; for i in 1..<(o.count - 1) { q[i] = P(x: (o[i-1].x + 2*o[i].x + o[i+1].x) / 4, y: (o[i-1].y + 2*o[i].y + o[i+1].y) / 4) }; o = q }
  return o
}
func pt(_ v: [Double]) -> [P] { stride(from: 0, to: v.count, by: 2).map { P(x: v[$0], y: v[$0 + 1]) } }
let left = pt([-241.02, -88.87, -244.9, -56.08, -258.44, -2.67, -268.68, 18.44,
               -289.86, 44.53, -319.66, 68.78, -358.36, 90.95])
let right = pt([-169, -2.67, -143.48, 33.86, -109.16, 65.02, -65.73, 90.94, -52, 97.58])
// the first four strokes have their own outline: the edges of the sign, carried on where they cross
let curves = [parse("M-239.3 -112.8C-239.3 -104.8 -240.3 -96.8 -241.02 -88.87C-241.37 -85.01 -241.75 -81.22 -242.15 -77.51C-242.55 -73.79 -242.98 -70.15 -243.44 -66.58C-243.89 -63.01 -244.38 -59.51 -244.9 -56.08C-247.6 -37.9 -251.9 -19.8 -258.44 -2.67C-259.39 -0.19 -260.74 3.08 -261.65 5.11C-262.52 7.05 -263.87 9.88 -265.07 12.16C-265.98 13.87 -267.4 16.39 -268.68 18.44C-276.71 31.16 -283.24 37.96 -289.86 44.53C-298.66 53.25 -306.95 60.15 -319.66 68.78C-332.27 77.35 -346.37 85.11 -358.36 90.95L-372.15 97.66L-335.73 141.97L-327.03 137.43C-310.3 128.71 -295.08 119.45 -281.4 109.61C-267.71 99.77 -255.56 89.34 -244.99 78.28C-234.74 67.55 -227.13 58.38 -218.11 43.2C-217.26 41.74 -216.46 40.32 -215.68 38.88C-214.9 37.43 -214.14 35.96 -213.39 34.47C-212.64 32.97 -211.91 31.45 -211.19 29.9C-198.6 2.7 -192.3 -26.4 -188.26 -56.08C-187.79 -59.51 -187.34 -63.01 -186.92 -66.59C-186.49 -70.16 -186.08 -73.81 -185.68 -77.52C-185.28 -81.23 -184.9 -85.02 -184.53 -88.87C-183.77 -96.8 -182.4 -104.8 -182.4 -112.8A28.45 28.45 0 0 0 -239.3 -112.8Z"),
              parse("M-211.19 29.9C-202.88 44.91 -193.06 58.93 -181.77 71.92C-170.49 84.91 -157.73 96.86 -143.55 107.78C-126.02 121.27 -111.24 129.88 -96.74 137.43L-87.98 142L-52 97.58L-65.73 90.94C-81.75 83.18 -96.22 74.54 -109.16 65.02C-120.15 56.94 -131.21 47.75 -143.48 33.86C-153.4 22.62 -161.95 10.4 -169 -2.67L-198 -56.4L-225 -20Z"),
              parse("M-358.37 -56.08L-72.54 -56.08L-68.29 -2.67L-343.3 -2.67Z"),
              parse("M-346.24 -142L-79.37 -142L-75.145 -88.87L-346.24 -88.87Z")]
let pens: [(line: [P], w: Double, from: Double, to: Double)] = [
  (relax(smooth([P(x: -210.85, y: -112.8)] + inset(left, 28.2) + [P(x: -385, y: 135)]), 260), 58.6, 0.4, 10.6),
  (relax(smooth([P(x: -219, y: -38)] + inset(right, -28.2) + [P(x: -40, y: 134)]), 120), 59.5, 9.7, 15.8),
  ([P(x: -374, y: -29.375), P(x: -40, y: -29.375)], 55.4, 14.6, 21.0),
  ([P(x: -362, y: -115.435), P(x: -48, y: -115.435)], 55.2, 19.8, 26.4),
  ([P(x: -103.5, y: -115.435), P(x: -92, y: 28)], 58, 25.4, 31.4),
]
func part(_ l: [P], _ share: Double) -> CGPath {
  let len = zip(l, l.dropFirst()).map { hypot($1.x - $0.x, $1.y - $0.y) }
  var left = len.reduce(0, +) * share
  let p = CGMutablePath(); p.move(to: l[0])
  for (i, d) in len.enumerated() {
    if left <= d { let k = left / d; p.addLine(to: P(x: l[i].x + (l[i + 1].x - l[i].x) * k, y: l[i].y + (l[i + 1].y - l[i].y) * k)); break }
    p.addLine(to: l[i + 1]); left -= d
  }
  return p
}

// ---- timing: the curves measured on the first animated logo, in its frames (24 per second)
func ease(_ x1: Double, _ x2: Double, _ x: Double) -> Double {
  if x <= 0 { return 0 }; if x >= 1 { return 1 }
  var lo = 0.0, hi = 1.0
  for _ in 0..<40 { let s = (lo + hi) / 2, u = 1 - s; if 3*u*u*s*x1 + 3*u*s*s*x2 + s*s*s < x { lo = s } else { hi = s } }
  let s = (lo + hi) / 2; return 3 * (1 - s) * s * s + s * s * s
}
func span(_ f: Double, _ a: Double, _ b: Double, _ x1: Double, _ x2: Double) -> Double { ease(x1, x2, (f - a) / (b - a)) }
let written = 31.4
let mid = P(x: box.midX, y: box.midY)
let finalX = Double(W) / 2 - (box.minX + 2097) / 2 * S       // x of the drawing's zero, at the end
// the playful movement: off at once, then a long slowdown. Two decays, a quick one and a slow one, with
// a start rounded over a tenth of a second; the paths stay the same, only their time changes.
let START = 50.3, LONG = 3.25               // frame of the start; seconds until everything is still
func left(_ t: Double, _ slow: Double) -> Double {   // what is left of the way, 1 to 0, t seconds in
  func raw(_ t: Double) -> Double {
    if t <= 0 { return 1 }; if t >= LONG { return 0 }
    func r(_ t: Double) -> Double { (1 - slow) * exp(-t / 0.219) + slow * exp(-t / 0.80) }
    return (r(t) - r(LONG)) / (1 - r(LONG))
  }
  var sum = 0.0, all = 0.0
  for i in 0..<24 { let u = (Double(i) + 0.5) / 24, w = min(u, 1 - u); sum += w * raw(t - 0.12 * u); all += w }
  return sum / all
}
func warp(_ f: Double, _ slow: Double) -> Double {
  if !playful || f <= START { return f }
  let way = 1 - left((f - START) / 24, slow)
  var lo = START, hi = 105.355
  for _ in 0..<44 { let m = (lo + hi) / 2; if span(m, 50.321, 105.355, 0.375, 0.009) < way { lo = m } else { hi = m } }
  return (lo + hi) / 2
}
let GROW = 0.07                             // the whole logo keeps growing by this much while it slows down
func whole(_ f: Double) -> Double { playful ? 1 - GROW * left((f - START) / 24, 0.8) : 1 }
func geometry(_ real: Double) -> (k: Double, cx: Double, nx: Double) {
  let f = warp(real, 0.10), g = warp(real, 0.24)      // the sign settles first and clears the way for the R
  let big = 368.7 / 201, held = 334.0 / 201
  var k = big + (held - big) * span(f, -0.818, 53.784, 0.442, 0.654)
  k += (1 - held) * span(f, 55.113, 76.209, 0.203, 0.357)
  let endX = finalX + mid.x * S
  let cx = Double(W) / 2 + (endX - Double(W) / 2) * span(f, 52.257, 96.978, 0.424, 0.001)
  // the name starts wholly behind the sign, its right edge a little inside the sign's own
  let hidden = Double(W) / 2 + (box.width / 2 * held - (playful ? 60 : 24)) * S - 2097 * S
  let nx = hidden + (finalX - hidden) * span(g, 50.321, 105.355, 0.375, 0.009)
  return (k, cx, nx)
}

// ---- one instant
// everything to the right of the sign: the name comes out from behind its silhouette
let ahead: CGPath = {
  let p = CGMutablePath()
  let gap = CGAffineTransform(translationX: 18, y: 0)
  p.addLines(between: pt([-81.8, -172, -79.37, -142, -68.29, -2.67, -52, 97.58, -47, 128, -47, 4000, 90000, 4000, 90000, -4000, -81.8, -4000]).map { $0.applying(gap) })
  p.closeSubpath(); return p
}()
// ---- the playful version: two letters arrive crooked and straighten up when all the rest is still
let crooked: [(i: Int, angle: Double, at: Double)] = [(7, 13, 1.15), (0, -11, 1.53)]   // letter, degrees, seconds after the start
func pose(_ i: Int, _ f: Double) -> (angle: Double, up: Double) {
  guard playful, let l = crooked.first(where: { $0.i == i }) else { return (0, 0) }
  let t = (f - START) / 24 - l.at, wind = 0.17         // first it winds up a little, then it lets go
  if t <= 0 { return (l.angle, 0) }
  if t < wind { return (l.angle * (1 + 0.14 * ease(0.4, 0.6, t / wind)), 0) }
  let s = t - wind; if s > 0.95 { return (0, 0) }
  let fade = 1 - ease(0.4, 0.6, (s - 0.6) / 0.35)
  return (l.angle * 1.14 * exp(-8 * s) * cos(2 * .pi * 2.2 * s) * fade, s < 0.3 ? 9 * sin(.pi * s / 0.3) : 0)
}
// ---- the brush: many bristles side by side, each with its own reach, and a few that run dry and fill in late
func noise(_ x: Double, _ seed: Int) -> Double {      // smooth, 0 to 1
  func h(_ i: Int) -> Double { let v = sin(Double(i) * 127.1 + Double(seed) * 311.7) * 43758.5453; return v - v.rounded(.down) }
  let i = Int(x.rounded(.down)), t = x - Double(i), u = t * t * (3 - 2 * t); return h(i) * (1 - u) + h(i + 1) * u
}
struct Bed { var p: [P]; var n: [P]; let step: Double; let len: Double }
func bed(_ line: [P], _ w: Double) -> Bed {           // the centre line, longer at both ends, in even steps
  func out(_ a: P, _ b: P, _ d: Double) -> P { let l = hypot(b.x - a.x, b.y - a.y); return P(x: b.x + (b.x - a.x) / l * d, y: b.y + (b.y - a.y) / l * d) }
  let l = [out(line[1], line[0], w / 2)] + line + [out(line[line.count - 2], line[line.count - 1], w / 2)]
  var d = [0.0]; for (a, b) in zip(l, l.dropFirst()) { d.append(d.last! + hypot(b.x - a.x, b.y - a.y)) }
  let m = Int(d.last! / 3), step = d.last! / Double(m); var p: [P] = [], k = 0
  for i in 0...m { let q = min(Double(i) * step, d.last!); while k < l.count - 2 && d[k + 1] < q { k += 1 }
    let t = (q - d[k]) / max(1e-9, d[k + 1] - d[k]); p.append(P(x: l[k].x + (l[k + 1].x - l[k].x) * t, y: l[k].y + (l[k + 1].y - l[k].y) * t)) }
  let n = p.indices.map { i -> P in let a = p[max(0, i - 3)], b = p[min(m, i + 3)], l = hypot(b.x - a.x, b.y - a.y); return P(x: -(b.y - a.y) / l, y: (b.x - a.x) / l) }
  return Bed(p: p, n: n, step: step, len: d.last!)
}
let beds = pens.map { bed($0.line, $0.w) }
func bristles(_ b: Bed, _ w: Double, _ e: Double, _ seed: Int) -> CGPath {
  let count = 44, gap = w * 1.05 / Double(count), all = CGMutablePath()
  for j in 0..<count {
    let x = Double(j), v = (x + 0.5) / Double(count) * 2 - 1, off = v * w * 0.525
    let lag = 20 * v * v + 26 * noise(x * 0.22, seed) + 13 * noise(x * 0.9, seed + 7)
    let dry = max(0, noise(x * 0.55, seed + 13) - 0.52) / 0.48          // how early this one runs out of ink
    let tip = 16 + 22 * noise(x * 1.7, seed + 3) + 210 * dry
    let head = e * (b.len + 62) - lag, soak = ease(0.4, 0.6, (e - 0.62) / 0.36)
    if head <= b.step { continue }
    let m = min(b.p.count - 1, Int(head / b.step))
    func at(_ i: Int, _ side: Double) -> P {
      let s = head - Double(i) * b.step
      var full = min(1, pow(max(0, s) / tip, dry > 0 ? 0.75 : 0.55))
      if dry > 0 { full *= 0.72 + 0.28 * noise(Double(i) * 0.16, seed + j * 5) }
      full = max(full, min(soak, max(0, s) / 14))
      let o = off + side * gap * 0.85 * full; return P(x: b.p[i].x + b.n[i].x * o, y: b.p[i].y + b.n[i].y * o)
    }
    let t = min(1, head / b.step - Double(m)), a = b.p[m], z = b.p[min(b.p.count - 1, m + 1)]
    var pts = (0...m).map { at($0, -1) }
    pts.append(P(x: a.x + (z.x - a.x) * t + b.n[m].x * off, y: a.y + (z.y - a.y) * t + b.n[m].y * off))
    pts += (0...m).reversed().map { at($0, 1) }
    all.addLines(between: pts); all.closeSubpath()
  }
  return all
}
func draw(_ c: CGContext, _ f: Double) {
  let g = geometry(f), z = whole(f)
  c.saveGState(); defer { c.restoreGState() }
  c.translateBy(x: Double(W) / 2, y: Double(H) / 2); c.scaleBy(x: z, y: z); c.translateBy(x: -Double(W) / 2, y: -Double(H) / 2)
  let place = CGAffineTransform(translationX: g.cx, y: Double(H) / 2).scaledBy(x: g.k * S, y: g.k * S).translatedBy(x: -mid.x, y: -mid.y)
  if f > 50.3 {
    c.saveGState()
    if g.nx < g.cx + (box.maxX - mid.x + 60) * g.k * S {
      c.concatenate(place); c.addPath(ahead); c.clip(); c.concatenate(place.inverted())
    }
    c.translateBy(x: g.nx, y: Double(H) / 2); c.scaleBy(x: S, y: S)
    for (i, (fill, p)) in name.enumerated() {
      let b = p.boundingBoxOfPath, q = pose(i, f)
      c.saveGState(); c.translateBy(x: b.midX, y: b.midY - q.up); c.rotate(by: q.angle * .pi / 180); c.translateBy(x: -b.midX, y: -b.midY)
      c.setFillColor(fill); c.addPath(p); c.fillPath(using: .evenOdd); c.restoreGState()
    }
    c.restoreGState()
  }
  c.saveGState(); c.concatenate(place)
  if f >= written { c.setFillColor(sign.0); c.addPath(sign.1); c.fillPath(using: .evenOdd) }
  else {
    c.setFillColor(sign.0)
    for (i, p) in pens.enumerated() where f > p.from {
      c.saveGState()
      if i < 4 { c.addPath(curves[i]); c.clip() } else { c.addPath(sign.1); c.clip(using: .evenOdd) }
      let e = ease(0.30, 0.62, (f - p.from) / (p.to - p.from))
      if playful { c.addPath(bristles(beds[i], p.w, e, i * 31 + 5)); c.fillPath(using: .winding) }
      else { c.addPath(part(p.line, e).copy(strokingWithWidth: p.w, lineCap: .round, lineJoin: .round, miterLimit: 4)); c.fillPath() }
      c.restoreGState()
    }
  }
  c.restoreGState()
}

// ---- one frame: samples of the open shutter, averaged at 16 bits, premultiplied RGBA
func frame(_ n: Int) -> [UInt16] {
  let step = 24.0 / Double(FPS), t = Double(n) * step
  let shutter = playful && t < written + 1 ? 0.45 : SHUTTER   // the brush stays sharp
  let open = shutter / 2 * step              // the shutter opens before the instant and closes after it
  let m = t - open < written || (t + open > 50.3 && t - open < 105.4) || (playful && t + open > 50.3 && t - open < START + LONG * 24) ? SUB : 4
  var sum = [UInt32](repeating: 0, count: W * H * 4), raw = [UInt8](repeating: 0, count: W * H * 4)
  let c = CGContext(data: &raw, width: W, height: H, bitsPerComponent: 8, bytesPerRow: W * 4, space: srgb, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
  c.translateBy(x: 0, y: CGFloat(H)); c.scaleBy(x: 1, y: -1)
  for s in 0..<m {
    c.clear(CGRect(x: 0, y: 0, width: W, height: H))
    if n > 0 { draw(c, t + ((Double(s) + 0.5) / Double(m) - 0.5) * shutter * step) }
    let b = c.data!.assumingMemoryBound(to: UInt8.self)
    sum.withUnsafeMutableBufferPointer { o in for i in 0..<o.count { o[i] &+= UInt32(b[i]) } }
  }
  let k = 65535.0 / Double(255 * m)
  return sum.map { UInt16((Double($0) * k).rounded()) }
}
func batch(_ r: Range<Int>) -> [[UInt16]] {
  var out = [[UInt16]](repeating: [], count: r.count); let lock = NSLock()
  DispatchQueue.concurrentPerform(iterations: r.count) { i in let f = frame(r.lowerBound + i); lock.lock(); out[i] = f; lock.unlock() }
  return out
}

let args = [CommandLine.arguments[0], CommandLine.arguments[1]] + CommandLine.arguments[3...]
if args[2] == "check" {
  func one(_ f: Double) -> [UInt8] {
    var r = [UInt8](repeating: 0, count: W * H * 4)
    r.withUnsafeMutableBytes { b in
      let c = CGContext(data: b.baseAddress, width: W, height: H, bitsPerComponent: 8, bytesPerRow: W * 4, space: srgb, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
      c.translateBy(x: 0, y: CGFloat(H)); c.scaleBy(x: 1, y: -1); draw(c, f) }
    return r }
  let a = one(written - 1e-6), b = one(written)
  var far = 0, x0 = W, x1 = 0, y0 = H, y1 = 0
  for i in stride(from: 3, to: a.count, by: 4) where abs(Int(a[i]) - Int(b[i])) > 40 { far += 1; let q = i / 4; x0 = min(x0, q % W); x1 = max(x1, q % W); y0 = min(y0, q / W); y1 = max(y1, q / W) }
  print("pixels apart", far, x0, x1, y0, y1); exit(0)
}
if args[2] == "preview" {
  let list = args[4...].map { Int($0)! }
  DispatchQueue.concurrentPerform(iterations: list.count) { i in
    var px = frame(list[i])
    let c = CGContext(data: &px, width: W, height: H, bitsPerComponent: 16, bytesPerRow: W * 8, space: srgb, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue | CGBitmapInfo.byteOrder16Little.rawValue)!
    let d = CGImageDestinationCreateWithURL(URL(fileURLWithPath: String(format: "%@/n_%03d.png", args[3], list[i])) as CFURL, "public.png" as CFString, 1, nil)!
    CGImageDestinationAddImage(d, c.makeImage()!, nil); CGImageDestinationFinalize(d)
  }
  exit(0)
}

if args[2] == "compare" {                    // the decoded video against the drawing, premultiplied, over 255
  let asset = AVURLAsset(url: URL(fileURLWithPath: args[3])), track = asset.tracks(withMediaType: .video)[0]
  print(track.formatDescriptions[0])
  let apart = "\(track.formatDescriptions[0])".contains("StraightAlpha")
  let list = args[4...].map { Int($0)! }
  DispatchQueue.concurrentPerform(iterations: list.count) { i in
    let r = try! AVAssetReader(asset: asset); r.timeRange = CMTimeRange(start: CMTime(value: CMTimeValue(list[i]), timescale: 60), duration: CMTime(value: 1, timescale: 60))
    let o = AVAssetReaderTrackOutput(track: track, outputSettings: [kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_64RGBALE])
    r.add(o); r.startReading(); let b = CMSampleBufferGetImageBuffer(o.copyNextSampleBuffer()!)!
    CVPixelBufferLockBaseAddress(b, .readOnly); let row = CVPixelBufferGetBytesPerRow(b), base = CVPixelBufferGetBaseAddress(b)!
    let q = frame(list[i]); var e = [0.0, 0, 0, 0], top = [0.0, 0, 0, 0], clear = 0, ink = 0.0
    for y in 0..<H { let l = (base + y * row).assumingMemoryBound(to: UInt16.self)
      for x in 0..<W { let k = (y * W + x) * 4; if q[k + 3] == 0 && l[x * 4 + 3] > 257 { clear += 1 }; if q[k + 3] > 0 { ink += 1 }
        for c in 0..<4 { let m = apart && c < 3 ? Double(l[x * 4 + 3]) / 65535 : 1, v = abs(Double(q[k + c]) - Double(l[x * 4 + c]) * m) / 257; e[c] += v * v; top[c] = max(top[c], v) } } }
    print("f", list[i], "rms sul disegno RGBA", e.map { String(format: "%.2f", sqrt($0 / max(1, ink))) }, "max", top.map { Int($0) }, "sporchi nel vuoto", clear)
  }
  exit(0)
}

// ---- export: one drawing for all the files
let dir = args[3]
let tags: [String: Any] = [AVVideoColorPrimariesKey: AVVideoColorPrimaries_ITU_R_709_2,
                           AVVideoTransferFunctionKey: AVVideoTransferFunction_IEC_sRGB, AVVideoYCbCrMatrixKey: AVVideoYCbCrMatrix_ITU_R_709_2]
// Color without alpha, for HEVC: WebKit multiplies by the alpha even when the file says it is done
// already, and the blurred edges turn dark. Clear pixels take the nearest color for a few pixels, so
// none bleeds in, then a plain ground, for the players that ignore the alpha.
func straight(_ px: [UInt16]) -> [UInt8] {
  var o = [UInt8](repeating: 0, count: W * H * 4), far = [Int32](repeating: 1 << 20, count: W * H)
  px.withUnsafeBufferPointer { s in o.withUnsafeMutableBufferPointer { o in far.withUnsafeMutableBufferPointer { far in
    for i in 0..<(W * H) {
      let a = UInt32(s[i * 4 + 3]); o[i * 4 + 3] = UInt8((a + 128) / 257)
      if a >= 1028 {                          // below 4 levels out of 255 the color is mostly rounding
        for c in 0..<3 { o[i * 4 + c] = UInt8(min(255, (UInt32(s[i * 4 + c]) * 255 + a / 2) / a)) }
        far[i] = 0 }
    }
    func take(_ i: Int, _ j: Int, _ d: Int32) {
      if far[j] + d < far[i] { far[i] = far[j] + d; for c in 0..<3 { o[i * 4 + c] = o[j * 4 + c] } } }
    for y in 0..<H { for x in 0..<W { let i = y * W + x
      if x > 0 { take(i, i - 1, 3) }
      if y > 0 { take(i, i - W, 3); if x > 0 { take(i, i - W - 1, 4) }; if x < W - 1 { take(i, i - W + 1, 4) } } } }
    for y in (0..<H).reversed() { for x in (0..<W).reversed() { let i = y * W + x
      if x < W - 1 { take(i, i + 1, 3) }
      if y < H - 1 { take(i, i + W, 3); if x < W - 1 { take(i, i + W + 1, 4) }; if x > 0 { take(i, i + W - 1, 4) } } } }
    let ground: [UInt8] = onWhite ? [255, 255, 255] : [21, 27, 26]
    for i in 0..<(W * H) where far[i] > 12 { for c in 0..<3 { o[i * 4 + c] = ground[c] } }
  } } }
  return o
}
final class Track {
  let writer: AVAssetWriter, input: AVAssetWriterInput, ad: AVAssetWriterInputPixelBufferAdaptor, deep: Bool
  init(_ file: String, _ codec: AVVideoCodecType) {
    let url = URL(fileURLWithPath: file); try? FileManager.default.removeItem(at: url)
    writer = try! AVAssetWriter(outputURL: url, fileType: .mov)
    var set: [String: Any] = [AVVideoWidthKey: W, AVVideoHeightKey: H, AVVideoColorPropertiesKey: tags, AVVideoCodecKey: codec]
    if codec == .hevcWithAlpha {
      set[AVVideoCompressionPropertiesKey] = [
        kVTCompressionPropertyKey_Quality as String: 1.0,
        kVTCompressionPropertyKey_TargetQualityForAlpha as String: 1.0,
        kVTCompressionPropertyKey_AlphaChannelMode as String: kVTAlphaChannelMode_StraightAlpha,
        // 8 bits: with 10 the alpha layer decodes with the wrong colors
        AVVideoProfileLevelKey: kVTProfileLevel_HEVC_Main_AutoLevel as String, AVVideoExpectedSourceFrameRateKey: FPS, AVVideoMaxKeyFrameIntervalKey: FPS]
    }
    input = AVAssetWriterInput(mediaType: .video, outputSettings: set); input.expectsMediaDataInRealTime = false
    deep = codec == .proRes4444             // ProRes takes the 16 bits as they are
    ad = AVAssetWriterInputPixelBufferAdaptor(assetWriterInput: input, sourcePixelBufferAttributes: [
      kCVPixelBufferPixelFormatTypeKey as String: (deep ? kCVPixelFormatType_64RGBALE : kCVPixelFormatType_32BGRA), kCVPixelBufferWidthKey as String: W, kCVPixelBufferHeightKey as String: H])
    writer.add(input); writer.shouldOptimizeForNetworkUse = true
    guard writer.startWriting() else { fatalError("\(writer.error!)") }
    writer.startSession(atSourceTime: .zero)
  }
  func add(_ px: [UInt16], _ n: Int) {
    var b: CVPixelBuffer?; CVPixelBufferPoolCreatePixelBuffer(nil, ad.pixelBufferPool!, &b)
    CVPixelBufferLockBaseAddress(b!, []); let row = CVPixelBufferGetBytesPerRow(b!), raw = CVPixelBufferGetBaseAddress(b!)!, base = raw.assumingMemoryBound(to: UInt8.self)
    if deep { px.withUnsafeBytes { s in for y in 0..<H { memcpy(raw + y * row, s.baseAddress! + y * W * 8, W * 8) } } }
    else { straight(px).withUnsafeBufferPointer { s in
      for y in 0..<H { for x in 0..<W { let i = (y * W + x) * 4, o = y * row + x * 4
        base[o] = s[i + 2]; base[o + 1] = s[i + 1]; base[o + 2] = s[i]; base[o + 3] = s[i + 3] } } } }
    CVPixelBufferUnlockBaseAddress(b!, [])
    CVBufferSetAttachment(b!, kCVImageBufferAlphaChannelModeKey, deep ? kCVImageBufferAlphaChannelMode_PremultipliedAlpha : kCVImageBufferAlphaChannelMode_StraightAlpha, .shouldPropagate)
    CVBufferSetAttachment(b!, kCVImageBufferColorPrimariesKey, kCVImageBufferColorPrimaries_ITU_R_709_2, .shouldPropagate)
    CVBufferSetAttachment(b!, kCVImageBufferTransferFunctionKey, kCVImageBufferTransferFunction_sRGB, .shouldPropagate)
    while !input.isReadyForMoreMediaData { usleep(2000) }
    guard ad.append(b!, withPresentationTime: CMTime(value: CMTimeValue(n), timescale: CMTimeScale(FPS))) else { fatalError("\(writer.error!)") }
  }
  func close() {
    input.markAsFinished(); writer.endSession(atSourceTime: CMTime(value: CMTimeValue(FRAMES), timescale: CMTimeScale(FPS)))
    let done = DispatchSemaphore(value: 0); writer.finishWriting { done.signal() }; done.wait()
    precondition(writer.status == .completed)
  }
}
func small(_ px: [UInt16], _ n: Int) {
  var px = px
  let info = CGImageAlphaInfo.premultipliedLast.rawValue | CGBitmapInfo.byteOrder16Little.rawValue
  let big = CGContext(data: &px, width: W, height: H, bitsPerComponent: 16, bytesPerRow: W * 8, space: srgb, bitmapInfo: info)!.makeImage()!
  let c = CGContext(data: nil, width: 1024, height: 240, bitsPerComponent: 8, bytesPerRow: 4096, space: srgb, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
  c.interpolationQuality = .high; c.draw(big, in: CGRect(x: 0, y: 0, width: 1024, height: 240))
  let d = CGImageDestinationCreateWithURL(URL(fileURLWithPath: String(format: "%@/f_%03d.png", dir, n)) as CFURL, "public.png" as CFString, 1, nil)!
  CGImageDestinationAddImage(d, c.makeImage()!, nil); CGImageDestinationFinalize(d)
}
try! FileManager.default.createDirectory(atPath: dir, withIntermediateDirectories: true)
let prores = Track(dir + "/prores.mov", .proRes4444), hevc = Track(dir + "/hevc.mov", .hevcWithAlpha)
var n = 0
while n < FRAMES {
  let r = n..<min(FRAMES, n + 10), list = batch(r)
  DispatchQueue.concurrentPerform(iterations: list.count + 2) { i in
    switch i {
    case list.count: for (k, px) in list.enumerated() { prores.add(px, r.lowerBound + k) }
    case list.count + 1: for (k, px) in list.enumerated() { hevc.add(px, r.lowerBound + k) }
    default: small(list[i], r.lowerBound + i)
    }
  }
  n = r.upperBound
}
prores.close(); hevc.close()
// AVAssetWriter writes HEVC with alpha only in a .mov: the same samples go in a .mp4, not encoded again
let mp4 = URL(fileURLWithPath: dir + "/hevc.mp4"); try? FileManager.default.removeItem(at: mp4)
let wrap = AVAssetExportSession(asset: AVURLAsset(url: URL(fileURLWithPath: dir + "/hevc.mov")), presetName: AVAssetExportPresetPassthrough)!
wrap.outputURL = mp4; wrap.outputFileType = .mp4; wrap.shouldOptimizeForNetworkUse = true
let wrapped = DispatchSemaphore(value: 0); wrap.exportAsynchronously { wrapped.signal() }; wrapped.wait()
precondition(wrap.status == .completed)
