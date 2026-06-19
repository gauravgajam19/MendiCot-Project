import os
from PIL import Image, ImageDraw

def process_logo(img_path):
    if not os.path.exists(img_path):
        return
        
    try:
        img = Image.open(img_path).convert("RGBA")
        
        # Add a 1-pixel border of white to ensure outer white is fully connected
        width, height = img.size
        expanded = Image.new("RGBA", (width + 2, height + 2), (255, 255, 255, 255))
        expanded.paste(img, (1, 1))
        
        magic_color = (255, 0, 128, 255)
        
        # Use a VERY strict threshold so it doesn't leak through anti-aliased black lines
        ImageDraw.floodfill(expanded, (0, 0), magic_color, thresh=5)
        
        img = expanded.crop((1, 1, width + 1, height + 1))
        
        datas = img.getdata()
        newData = []
        for item in datas:
            # If it's the magic color, make it transparent
            if item == magic_color:
                newData.append((255, 255, 255, 0))
            else:
                # To remove tiny white edges around the dark text/cards (anti-aliasing halo),
                # we could adjust the alpha of near-white pixels, but it's safer to just
                # use the drop-shadow in CSS to make any slight white halo look like a glow!
                newData.append(item)
                
        img.putdata(newData)
        img.save(img_path, "PNG")
        print(f"Processed {img_path} with strict floodfill")
        
    except Exception as e:
        print(f"Error: {e}")

process_logo("frontend/assets/logo.png")
process_logo("frontend/favicon.png")
process_logo("frontend/apple-touch-icon.png")
