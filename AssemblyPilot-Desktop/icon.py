from PIL import Image, ImageDraw

image = Image.new("RGBA", (256, 256))
draw = ImageDraw.Draw(image)
draw.rounded_rectangle((0, 0, 255, 255), radius=56, fill="#182942")
for height, color in [(146, "#448aff"), (110, "#83c5ff"), (74, "white")]:
    draw.polygon([(128, height-38), (219, height+4), (128, height+47),
                  (37, height+4)], fill=color)
    draw.polygon([(128, height-13), (166, height+4), (128, height+22),
                  (90, height+4)], fill="#182942")
image.save("pilot.ico", sizes=[(size, size) for size in [16, 24, 32, 48, 64, 128, 256]])
