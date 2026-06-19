import os
from PIL import Image, ImageDraw

def remove_outer_white(img_path):
    try:
        if not os.path.exists(img_path):
            print(f"File not found: {img_path}")
            return
            
        img = Image.open(img_path).convert("RGBA")
        
        # We will do a flood fill starting from the top-left corner
        # First, add a 1-pixel border of white to ensure all outer white is connected
        width, height = img.size
        expanded = Image.new("RGBA", (width + 2, height + 2), (255, 255, 255, 255))
        expanded.paste(img, (1, 1))
        
        # Magic color to fill
        magic_color = (255, 0, 128, 255)
        
        # Flood fill from (0,0) which is guaranteed to be the added border
        ImageDraw.floodfill(expanded, (0, 0), magic_color, thresh=60)
        
        # Crop back to original size
        img = expanded.crop((1, 1, width + 1, height + 1))
        
        # Replace magic_color with transparent
        datas = img.getdata()
        newData = []
        for item in datas:
            if item == magic_color:
                newData.append((255, 255, 255, 0))
            else:
                newData.append(item)
                
        img.putdata(newData)
        img.save(img_path, "PNG")
        print(f"Processed {img_path}")
    except Exception as e:
        print(f"Error processing {img_path}: {e}")

# Overwrite original images
remove_outer_white("frontend/assets/logo.png")
remove_outer_white("frontend/favicon.png")
remove_outer_white("frontend/apple-touch-icon.png")
