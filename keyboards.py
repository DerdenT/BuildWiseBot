# keyboards.py
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo

def main_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎮 Подобрать сборку", callback_data="choose_goal")],
        [InlineKeyboardButton(text="🌐 Каталог сборок", web_app=WebAppInfo(url="https://buildwise.ru.tuna.am"))],
        [InlineKeyboardButton(text="✍️ Предложить свою сборку", callback_data="propose")],
        [InlineKeyboardButton(text="🔓 Полный доступ", callback_data="request_access")],
        [InlineKeyboardButton(text="ℹ️ Справка", callback_data="help")],
    ])

def goal_choice():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎮 Игры", callback_data="goal_games"),
         InlineKeyboardButton(text="🎬 Монтаж", callback_data="goal_video")],
        [InlineKeyboardButton(text="📊 Офис", callback_data="goal_office")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="main_menu")]
    ])

def builds_list_keyboard(builds, goal: str):
    buttons = []
    emoji = {"games": "🎮", "video": "🎬", "office": "📊"}.get(goal, "🖥")
    for b in builds:
        fps = b['fps_estimate']
        if goal == "games" and fps and fps > 0:
            ratio = b['price_rub'] / fps
            label = f"{emoji} {b['name']} — {b['price_rub']}₽ (~{ratio:.0f}₽/FPS)"
        else:
            label = f"{emoji} {b['name']} — {b['price_rub']}₽"
        buttons.append([InlineKeyboardButton(text=label, callback_data=f"build_{b['id']}")])
    buttons.append([InlineKeyboardButton(text="🔙 Назад", callback_data="choose_goal")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def build_detail_keyboard(build_id, price_rub, back_callback="goal_back_games", has_access=False, user_rating=None):
    build_link = f"https://t.me/BuildWise1Bot?start=build_{build_id}"
    buttons = []
    if has_access:
        buttons.append([InlineKeyboardButton(text="📋 Список комплектующих", callback_data=f"copy_components_{build_id}")])
    else:
        buttons.append([InlineKeyboardButton(text="🔓 Получить полный доступ", callback_data="request_access")])
    buttons.append([InlineKeyboardButton(text="🔙 К списку", callback_data=back_callback)])
    buttons.append([InlineKeyboardButton(text="📤 Поделиться", switch_inline_query=f"Смотри сборку: {build_link}")])
    
    # Звёзды с учётом текущей оценки
    star_buttons = []
    for i in range(1, 6):
        if user_rating and i <= user_rating:
            text = f"{i}★"
        else:
            text = f"{i}☆"
        star_buttons.append(InlineKeyboardButton(text=text, callback_data=f"rate_{build_id}_{i}"))
    buttons.append(star_buttons)
    
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def admin_main():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📋 Предложения пользователей", callback_data="admin_proposals")],
        [InlineKeyboardButton(text="➕ Добавить сборку", callback_data="admin_addbuild")],
        [InlineKeyboardButton(text="✏️ Редактировать / удалить", callback_data="admin_listbuilds")],
        [InlineKeyboardButton(text="🔑 Управление доступом", callback_data="admin_access")],
        [InlineKeyboardButton(text="📈 Статистика", callback_data="admin_stats")],
        [InlineKeyboardButton(text="🔙 Главное меню", callback_data="main_menu")]
    ])

def admin_access_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Добавить доступ", callback_data="admin_access_add")],
        [InlineKeyboardButton(text="🗑 Удалить доступ", callback_data="admin_access_remove")],
        [InlineKeyboardButton(text="📋 Список доступов", callback_data="admin_access_list")],
        [InlineKeyboardButton(text="🔙 Админ-панель", callback_data="admin_menu")]
    ])

def proposals_keyboard(proposals):
    buttons = []
    for p in proposals:
        emoji = {"games": "🎮", "video": "🎬", "office": "📊"}.get(p['goal'], "🖥")
        buttons.append([InlineKeyboardButton(
            text=f"{emoji} #{p['id']} от @{p['username']} ({p['goal']})",
            callback_data=f"prop_{p['id']}")])
    buttons.append([InlineKeyboardButton(text="🔙 Назад", callback_data="admin_menu")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def proposal_action(prop_id):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Одобрить и добавить", callback_data=f"approve_{prop_id}"),
         InlineKeyboardButton(text="❌ Отклонить", callback_data=f"reject_{prop_id}")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="admin_proposals")]
    ])

def admin_builds_list(builds):
    buttons = []
    for b in builds:
        emoji = {"games": "🎮", "video": "🎬", "office": "📊"}.get(b['goal'], "🖥")
        buttons.append([InlineKeyboardButton(
            text=f"{emoji} ID{b['id']} {b['name']} ({b['goal']})",
            callback_data=f"adminedit_{b['id']}")])
    buttons.append([InlineKeyboardButton(text="🔙 Назад", callback_data="admin_menu")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def build_edit_actions(build_id):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✏️ Название", callback_data=f"editfield_name_{build_id}"),
         InlineKeyboardButton(text="📝 Описание", callback_data=f"editfield_desc_{build_id}")],
        [InlineKeyboardButton(text="💰 Цена", callback_data=f"editfield_price_{build_id}"),
         InlineKeyboardButton(text="🎮 FPS", callback_data=f"editfield_fps_{build_id}")],
        [InlineKeyboardButton(text="🔧 Комплектующие", callback_data=f"editfield_comp_{build_id}")],
        [InlineKeyboardButton(text="🖼 Фото", callback_data=f"editfield_photo_{build_id}")],
        [InlineKeyboardButton(text="❌ Удалить сборку", callback_data=f"deletebuild_{build_id}")],
        [InlineKeyboardButton(text="🔙 К списку", callback_data="admin_listbuilds")]
    ])

def confirm_delete(build_id):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Да, удалить", callback_data=f"confirmdelete_{build_id}"),
         InlineKeyboardButton(text="❌ Нет, отмена", callback_data=f"adminedit_{build_id}")]
    ])