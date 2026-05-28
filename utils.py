# utils.py
from PIL import Image, ImageDraw, ImageFont
import io
import json

def generate_build_image(name, components_json, total_price):
    components = json.loads(components_json)
    img = Image.new('RGB', (600, 100 + 40 * len(components)), color=(30, 30, 30))
    draw = ImageDraw.Draw(img)
    try:
        font_title = ImageFont.truetype("arial.ttf", 24)
        font_text = ImageFont.truetype("arial.ttf", 18)
    except:
        font_title = ImageFont.load_default()
        font_text = ImageFont.load_default()

    draw.text((20, 20), f"Сборка: {name}", fill=(255, 215, 0), font=font_title)
    y = 60
    for item in components:
        draw.text((20, y), f"• {item}", fill=(255, 255, 255), font=font_text)
        y += 30
    draw.text((20, y + 10), f"Итого: {total_price}₽", fill=(0, 255, 0), font=font_title)
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    buf.seek(0)
    return buf