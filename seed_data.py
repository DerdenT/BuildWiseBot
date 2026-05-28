# seed_data.py
import asyncio
import json
import database as db

async def seed():
    await db.init_db()

    # ----------------- Игровая (бюджетная) -----------------
    await db.add_build(
        goal="games",
        name="КиберСтарт 1080p",
        description=(
            "Сборка для комфортного гейминга в Full HD. "
            "Тянет все популярные онлайн-проекты и большинство ААА-игр на высоких настройках. "
            "Отличный старт для тех, кто хочет играть здесь и сейчас."
        ),
        price=68500,
        fps=85,   # средний в Cyberpunk 2077 на высоких
        image_id=None,
        components=json.dumps([
            "Процессор: AMD Ryzen 5 7500F (OEM)",
            "Видеокарта: Palit GeForce RTX 4060 Dual (8GB)",
            "Материнская плата: Gigabyte B650M D3HP",
            "Оперативная память: 16GB DDR5 5600MHz Kingston Fury Beast",
            "SSD: 1TB ADATA Legend 800 NVMe M.2",
            "Блок питания: 650W Deepcool PF650",
            "Корпус: Deepcool CC360 ARGB Black"
        ], ensure_ascii=False)
    )

    # ----------------- Игровая (мощная) -----------------
    await db.add_build(
        goal="games",
        name="Топ-игровая 1440p",
        description=(
            "Сборка для 2K-гейминга на ультрах с трассировкой лучей. "
            "Справится с любыми современными играми и потоковой трансляцией без компромиссов. "
            "Запас производительности на 3-4 года."
        ),
        price=152000,
        fps=120,  # Cyberpunk 2077 на ультрах с RT
        image_id=None,
        components=json.dumps([
            "Процессор: AMD Ryzen 7 7800X3D (OEM)",
            "Видеокарта: MSI GeForce RTX 4070 Ti Super Ventus 2X (16GB)",
            "Материнская плата: ASUS TUF Gaming B650-Plus WiFi",
            "Оперативная память: 32GB DDR5 6000MHz Corsair Vengeance RGB",
            "SSD: 2TB Samsung 980 Pro NVMe M.2",
            "Блок питания: 850W Corsair RM850e (80+ Gold)",
            "Корпус: Lian Li LANCOOL 216 RGB Black"
        ], ensure_ascii=False)
    )

    # ----------------- Монтаж -----------------
    await db.add_build(
        goal="video",
        name="Видеостудия 4K",
        description=(
            "Сборка для профессионального видеомонтажа в Premiere Pro, DaVinci Resolve и After Effects. "
            "Быстрый рендеринг 4K-контента, комфортная работа с цветокоррекцией и эффектами. "
            "Большой объём оперативной памяти и скоростное хранилище для исходников."
        ),
        price=127500,
        fps=0,   # для неигровых FPS не применим
        image_id=None,
        components=json.dumps([
            "Процессор: Intel Core i7-14700K (BOX)",
            "Видеокарта: Gigabyte GeForce RTX 4060 Ti Aero (16GB)",
            "Материнская плата: MSI MAG Z790 Tomahawk WiFi",
            "Оперативная память: 64GB DDR5 5200MHz Kingston Fury Beast",
            "SSD системный: 1TB Samsung 990 Pro NVMe M.2",
            "SSD для проектов: 2TB Kingston KC3000 NVMe M.2",
            "Блок питания: 750W be quiet! Pure Power 12 M (80+ Gold)",
            "Корпус: Fractal Design Meshify 2 Black Solid"
        ], ensure_ascii=False)
    )

    # ----------------- Офис -----------------
    await db.add_build(
        goal="office",
        name="Офисный минималист",
        description=(
            "Тихая и компактная сборка для работы с документами, веб-сёрфинга и видеозвонков. "
            "Энергоэффективные компоненты без лишнего шума. Идеально для дома или офиса."
        ),
        price=31500,
        fps=0,
        image_id=None,
        components=json.dumps([
            "Процессор: Intel Core i3-12100 (BOX)",
            "Видеокарта: встроенная Intel UHD Graphics 730",
            "Материнская плата: ASUS Prime H610M-K D4",
            "Оперативная память: 16GB DDR4 3200MHz Kingston Fury",
            "SSD: 512GB Kingston NV2 NVMe M.2",
            "Блок питания: 450W Deepcool PF450",
            "Корпус: Ginzzu A310 Black (mATX)"
        ], ensure_ascii=False)
    )

    print("Готово: 4 сборки добавлены.")

asyncio.run(seed())