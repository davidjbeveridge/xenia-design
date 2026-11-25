import CoreGraphics
import Foundation
import ImageIO

// inspect_raster IMAGE x,y x,y ...  Pixel coordinates from the top left.
let args = CommandLine.arguments
let url = URL(fileURLWithPath: args[1])
let source = CGImageSourceCreateWithURL(url as CFURL, nil)!
let image = CGImageSourceCreateImageAtIndex(source, 0, nil)!
let w = image.width, h = image.height
var rgba = [UInt8](repeating: 0, count: w*h*4)
let locations = args.dropFirst(2).map { $0.split(separator:",").compactMap { Int($0) } }
var rgb = [[Int]]()
rgba.withUnsafeMutableBytes { data in
    let ctx = CGContext(data: data.baseAddress, width: w, height: h, bitsPerComponent: 8, bytesPerRow: w*4,
                        space: CGColorSpace(name: CGColorSpace.sRGB)!,
                        bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
    ctx.draw(image, in: CGRect(x: 0, y: 0, width: w, height: h))
    for point in locations {
        precondition(point.count == 2 && point[0] > 1 && point[0] < w-2 && point[1] > 1 && point[1] < h-2)
        rgb.append((0..<3).map { channel in
            var values = [Int]()
            for dy in -2...2 {
                for dx in -2...2 {
                    values.append(Int(data[((point[1]+dy)*w + point[0]+dx)*4+channel]))
                }
            }
            return values.sorted()[12]
        })
    }
}
let result: [String:Any] = ["width":w, "height":h, "rgb":rgb]
let output = try JSONSerialization.data(withJSONObject:result,options:[.sortedKeys])
print(String(decoding:output,as:UTF8.self))
