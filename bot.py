# bot.py
import asyncio
import logging
import json
import signal
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import Message
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.exceptions import TelegramBadRequest
from aiohttp import ClientSession
from aiohttp_socks import ProxyConnector

import config
import database as db
import keyboards as kb
import utils

logging.basicConfig(level=logging.INFO)
logging.getLogger("asyncio").setLevel(logging.CRITICAL)

# ---------- SOCKS5-сессия ----------
class SocksAiohttpSession(AiohttpSession):
    def __init__(self, proxy_url: str, limit: int = 5, **kwargs):
        super().__init__(**kwargs)
        self.proxy_url = proxy_url
        self.limit = limit

    async def create_session(self) -> ClientSession:
        connector = ProxyConnector.from_url(
            self.proxy_url,
            limit=self.limit,
            limit_per_host=self.limit,
            ttl_dns_cache=300
        )
        return ClientSession(connector=connector)

    async def close(self):
        if self._session:
            await self._session.close()
        await super().close()
# ------------------------------------

class ProposeStates(StatesGroup):
    goal = State()
    budget_min = State()
    budget_max = State()
    name = State()
    components = State()
    photo = State()

class AddBuildStates(StatesGroup):
    goal = State()
    name = State()
    description = State()
    price = State()
    fps = State()
    components = State()
    photo = State()

class EditBuildStates(StatesGroup):
    waiting_for_value = State()

class AccessStates(StatesGroup):
    waiting_for_username_add = State()
    waiting_for_username_remove = State()
    waiting_for_reject_comment = State()

def is_admin(user_id: int) -> bool:
    return user_id in config.ADMIN_IDS

async def safe_answer(callback: types.CallbackQuery, text: str = None, show_alert: bool = False):
    try:
        await callback.answer(text=text, show_alert=show_alert)
    except TelegramBadRequest:
        pass

def fps_display(build) -> str:
    fps_val = build['fps_estimate']
    return f"<b>{fps_val} FPS</b>" if fps_val else "не указан"

def build_detail_text(build, avg_rating: float = None, has_access: bool = False) -> str:
    components = json.loads(build['components'])
    if has_access:
        comp_list = "\n".join(f"  • {c}" for c in components)
    else:
        visible = components[:2]
        hidden_count = len(components) - 2
        comp_list = "\n".join(f"  • {c}" for c in visible)
        comp_list += f"\n  • ... и еще {hidden_count} компонентов"
        comp_list += "\n\n🔓 <i>Полный список доступен после получения доступа</i>"
    rating_str = f"\n{'⭐' * int(avg_rating)} ({avg_rating})" if avg_rating else ""
    goal_emoji = {"games": "🎮", "video": "🎬", "office": "📊"}.get(build['goal'], "🖥")
    return (
        f"<b>{goal_emoji} {build['name']}</b>\n"
        f"━━━━━━━━━━━━━━━━\n"
        f"💰 Цена: <b>{build['price_rub']}₽</b>\n"
        f"🎯 FPS: {fps_display(build)}\n"
        f"📝 {build['description']}\n"
        f"{rating_str}\n"
        f"━━━━━━━━━━━━━━━━\n"
        f"🔧 <b>Комплектующие:</b>\n{comp_list}"
    )

async def main():
    session = SocksAiohttpSession(proxy_url="socks5://sdKF8p:C1sWk3@147.45.87.98:8000", limit=5)
    bot = Bot(token=config.BOT_TOKEN, session=session)
    dp = Dispatcher(storage=MemoryStorage())

    # --------------------- /start (обычный и deep-link) ---------------------
    @dp.message(Command("start"))
    async def cmd_start(message: Message, state: FSMContext, command: CommandObject):
        await state.clear()
        args = command.args
        if args and args.startswith("build_"):
            try:
                build_id = int(args.split("_")[1])
                build = await db.get_build_by_id(build_id)
                if build:
                    avg_rating = await db.get_average_rating(build_id)
                    has_access = await db.has_full_access(message.from_user.id, message.from_user.username or "")
                    user_rating = await db.get_user_rating(message.from_user.id, build_id)
                    text = build_detail_text(build, avg_rating=avg_rating, has_access=has_access)
                    kb_detail = kb.build_detail_keyboard(build_id, build['price_rub'], has_access=has_access, user_rating=user_rating)
                    if build['image_id']:
                        await message.answer_photo(photo=build['image_id'], caption=text, parse_mode="HTML", reply_markup=kb_detail)
                    else:
                        await message.answer(text, parse_mode="HTML", reply_markup=kb_detail)
                    return
            except Exception:
                pass
        await message.answer(
            "🖥 <b>Build Wise</b> — умный подбор ПК\n\n"
            "▫️ Готовые сборки для игр, монтажа и офиса\n"
            "▫️ Сортировка по цене и FPS\n"
            "▫️ Сравнение, рейтинги и доступ\n\n"
            "👇 Выберите действие:",
            parse_mode="HTML",
            reply_markup=kb.main_menu()
        )

    # --------------------- Главное меню ---------------------
    @dp.callback_query(F.data == "main_menu")
    async def show_main_menu(callback: types.CallbackQuery, state: FSMContext):
        data = await state.get_data()
        photo_msg_id = data.get('photo_msg_id')
        if photo_msg_id:
            try:
                await bot.delete_message(callback.message.chat.id, photo_msg_id)
            except Exception:
                pass
        await state.clear()
        try:
            await callback.message.delete()
        except TelegramBadRequest:
            pass
        await callback.message.answer("🖥 <b>Главное меню</b>", parse_mode="HTML", reply_markup=kb.main_menu())
        await safe_answer(callback)

    @dp.callback_query(F.data == "choose_goal")
    async def choose_goal(callback: types.CallbackQuery):
        try:
            await callback.message.edit_text("🎯 <b>Выберите цель сборки</b>", parse_mode="HTML", reply_markup=kb.goal_choice())
        except TelegramBadRequest:
            pass
        await safe_answer(callback)

    # ---------- Справка ----------
    @dp.message(Command("help"))
    async def cmd_help(message: Message):
        text = (
            "🖥 <b>Build Wise — Справка</b>\n\n"
            "<b>Основные команды:</b>\n"
            "/start — Главное меню\n"
            "/help — Эта справка\n"
            "/admin — Админ‑панель (только для админов)\n\n"
            "<b>Что умеет бот:</b>\n"
            "🎮 <b>Подобрать сборку</b> — выбор ПК под игры, монтаж или офис\n"
            "✍️ <b>Предложить сборку</b> — отправьте свой вариант администратору\n"
            "🌐 <b>Каталог сборок</b> — Web‑лендинг с поиском, фото и сравнением\n"
            "🔓 <b>Полный доступ</b> — получите доступ ко всем комплектующим\n"
            "⭐ <b>Рейтинг</b> — оценивайте сборки от 1 до 5 звёзд\n"
            "📤 <b>Поделиться</b> — отправьте сборку другу\n"
            "📋 <b>Список комплектующих</b> — получите список в чат\n\n"
            "По вопросам: @f1ver1"
        )
        await message.answer(text, parse_mode="HTML")

    @dp.callback_query(F.data == "help")
    async def help_callback(callback: types.CallbackQuery):
        text = (
            "🖥 <b>Build Wise — Справка</b>\n"
            "━━━━━━━━━━━━━━━━\n"
            "🎮 <b>Подобрать сборку</b> — выбор ПК под игры, монтаж или офис\n"
            "✍️ <b>Предложить сборку</b> — отправьте свой вариант администратору\n"
            "🌐 <b>Каталог сборок</b> — Web‑лендинг с поиском и сравнением\n"
            "🔓 <b>Полный доступ</b> — получите доступ ко всем комплектующим\n"
            "⭐ <b>Рейтинг</b> — оценивайте сборки от 1 до 5 звёзд\n"
            "📤 <b>Поделиться</b> — отправьте сборку другу\n"
            "📋 <b>Список комплектующих</b> — получите список в чат\n\n"
            "По вопросам: @f1ver1"
        )
        try:
            await callback.message.edit_text(text, parse_mode="HTML", reply_markup=kb.main_menu())
        except TelegramBadRequest:
            pass
        await safe_answer(callback)

    # ---------- Запрос полного доступа ----------
    @dp.callback_query(F.data == "request_access")
    async def request_access(callback: types.CallbackQuery):
        text = (
            "🔓 <b>Получение полного доступа</b>\n"
            "━━━━━━━━━━━━━━━━\n\n"
            "Для получения доступа ко всем сборкам:\n\n"
            "1️⃣ Переведите <b>100₽</b> на карту:\n"
            "<code>2200 7000 0000 0000</code> (Сбербанк)\n\n"
            "2️⃣ В комментарии к переводу укажите:\n"
            f"<code>@{callback.from_user.username or callback.from_user.id}</code>\n\n"
            "3️⃣ Доступ будет открыт в течение 24 часов\n\n"
            "<i>После активации вы увидите полный список комплектующих во всех сборках</i>"
        )
        await callback.message.edit_text(text, parse_mode="HTML", reply_markup=kb.main_menu())
        await safe_answer(callback)

    # ---------- Предложение сборки ----------
    @dp.callback_query(F.data == "propose")
    async def start_propose(callback: types.CallbackQuery, state: FSMContext):
        await state.set_state(ProposeStates.goal)
        try:
            await callback.message.edit_text(
                "📨 <b>Предложить свою сборку</b>\n\n"
                "Для начала выберите, для какой цели вы подбираете ПК:",
                parse_mode="HTML",
                reply_markup=kb.goal_choice()
            )
        except TelegramBadRequest:
            pass
        await safe_answer(callback)

    @dp.callback_query(ProposeStates.goal, F.data.startswith("goal_"))
    async def propose_goal(callback: types.CallbackQuery, state: FSMContext):
        goal = callback.data.split("_")[1]
        await state.update_data(goal=goal)
        await state.set_state(ProposeStates.budget_min)
        try:
            await callback.message.edit_text("💰 Введите <b>минимальный</b> бюджет (в рублях):", parse_mode="HTML")
        except TelegramBadRequest:
            pass
        await safe_answer(callback)

    @dp.message(ProposeStates.budget_min, F.text.regexp(r'^\d+$'))
    async def propose_budget_min(message: Message, state: FSMContext):
        await state.update_data(budget_min=int(message.text.strip()))
        await state.set_state(ProposeStates.budget_max)
        await message.answer("💰 Введите <b>максимальный</b> бюджет (в рублях):", parse_mode="HTML")

    @dp.message(ProposeStates.budget_max, F.text.regexp(r'^\d+$'))
    async def propose_budget_max(message: Message, state: FSMContext):
        data = await state.get_data()
        max_budget = int(message.text.strip())
        if max_budget < data['budget_min']:
            await message.answer("❌ Максимальный бюджет должен быть не меньше минимального. Повторите ввод.")
            return
        await state.update_data(budget_max=max_budget)
        await state.set_state(ProposeStates.name)
        await message.answer("✏️ Введите <b>название</b> вашей сборки:", parse_mode="HTML")

    @dp.message(ProposeStates.name, F.text)
    async def propose_name(message: Message, state: FSMContext):
        name = message.text.strip()
        if len(name) < 2:
            await message.answer("❌ Название должно содержать хотя бы 2 символа. Повторите ввод.")
            return
        await state.update_data(name=name)
        await state.set_state(ProposeStates.components)
        template = (
            "🔧 <b>Заполните список комплектующих по шаблону:</b>\n\n"
            "<i>Скопируйте текст ниже, вставьте в поле ввода и замените на свои данные:</i>\n\n"
            "<code>Процессор: \n"
            "Видеокарта: \n"
            "Материнская плата: \n"
            "Оперативная память: \n"
            "SSD/HDD: \n"
            "Блок питания: \n"
            "Корпус: \n"
            "Охлаждение: </code>\n\n"
            "<i>Если какого-то компонента нет — напишите \"нет\"</i>"
        )
        await message.answer(template, parse_mode="HTML")

    @dp.message(ProposeStates.budget_min)
    @dp.message(ProposeStates.budget_max)
    async def propose_budget_invalid(message: Message):
        await message.answer("❌ Пожалуйста, введите целое число (например, 10000).")

    @dp.message(ProposeStates.components, F.text)
    async def propose_components(message: Message, state: FSMContext):
        text = message.text.strip()
        lines = [line for line in text.split('\n') if line.strip() and ':' in line]
        if len(lines) < 3:
            await message.answer(
                "⚠️ Пожалуйста, заполните хотя бы 3 пункта из шаблона.\n"
                "Используйте формат: <code>Название: значение</code>",
                parse_mode="HTML"
            )
            return
        await state.update_data(components=text)
        await state.set_state(ProposeStates.photo)
        await message.answer("📸 При желании отправьте фото вашей сборки или нажмите /skip, чтобы пропустить.")

    @dp.message(ProposeStates.photo, F.photo)
    async def propose_photo(message: Message, state: FSMContext):
        photo_id = message.photo[-1].file_id
        data = await state.get_data()
        await db.add_proposal(
            user_id=message.from_user.id,
            username=message.from_user.username or str(message.from_user.id),
            goal=data['goal'],
            name=data['name'],
            budget_min=data['budget_min'],
            budget_max=data['budget_max'],
            components=data['components'],
            image_id=photo_id
        )
        text = (
            f"📩 <b>Новое предложение!</b>\n"
            f"━━━━━━━━━━━━━━━━\n"
            f"👤 От: @{message.from_user.username or message.from_user.id}\n"
            f"🎯 Цель: {data['goal']}\n"
            f"✏️ Название: {data['name']}\n"
            f"💰 Бюджет: {data['budget_min']} – {data['budget_max']}₽\n"
            f"━━━━━━━━━━━━━━━━\n"
            f"🔧 {data['components'][:200]}{'...' if len(data['components']) > 200 else ''}"
        )
        for admin_id in config.ADMIN_IDS:
            try:
                await bot.send_message(admin_id, text, parse_mode="HTML")
            except Exception:
                pass
        await message.answer("✅ Ваше предложение отправлено администратору на рассмотрение.", reply_markup=kb.main_menu())
        await state.clear()

    @dp.message(ProposeStates.photo, Command("skip"))
    async def propose_skip_photo(message: Message, state: FSMContext):
        data = await state.get_data()
        await db.add_proposal(
            user_id=message.from_user.id,
            username=message.from_user.username or str(message.from_user.id),
            goal=data['goal'],
            name=data['name'],
            budget_min=data['budget_min'],
            budget_max=data['budget_max'],
            components=data['components'],
            image_id=None
        )
        text = (
            f"📩 <b>Новое предложение!</b>\n"
            f"━━━━━━━━━━━━━━━━\n"
            f"👤 От: @{message.from_user.username or message.from_user.id}\n"
            f"🎯 Цель: {data['goal']}\n"
            f"✏️ Название: {data['name']}\n"
            f"💰 Бюджет: {data['budget_min']} – {data['budget_max']}₽\n"
            f"━━━━━━━━━━━━━━━━\n"
            f"🔧 {data['components'][:200]}{'...' if len(data['components']) > 200 else ''}"
        )
        for admin_id in config.ADMIN_IDS:
            try:
                await bot.send_message(admin_id, text, parse_mode="HTML")
            except Exception:
                pass
        await message.answer("✅ Ваше предложение отправлено администратору на рассмотрение.", reply_markup=kb.main_menu())
        await state.clear()

    # ---------- Показ сборок ----------
    @dp.callback_query(F.data.startswith("goal_"))
    async def show_builds_for_goal(callback: types.CallbackQuery, state: FSMContext):
        goal = callback.data.split("_")[1]
        await state.update_data(current_goal=goal)
        builds = await db.get_builds_by_goal_sorted(goal)
        goal_names = {"games": "🎮 Игровые сборки", "video": "🎬 Сборки для монтажа", "office": "📊 Офисные сборки"}
        title = goal_names.get(goal, "Сборки")
        if not builds:
            try:
                await callback.message.edit_text(f"<b>{title}</b>\n\nПока здесь ничего нет 😔", parse_mode="HTML", reply_markup=kb.goal_choice())
            except TelegramBadRequest:
                pass
            await safe_answer(callback)
            return
        kb_current = kb.builds_list_keyboard(builds, goal)
        kb_current.inline_keyboard[-1][0].callback_data = "choose_goal"
        try:
            await callback.message.edit_text(f"<b>{title}</b>\n\nВыберите подходящий вариант:", parse_mode="HTML", reply_markup=kb_current)
        except TelegramBadRequest:
            pass
        await safe_answer(callback)

    @dp.callback_query(F.data.startswith("build_"))
    async def show_build_detail(callback: types.CallbackQuery, state: FSMContext):
        build_id = int(callback.data.split("_")[1])
        build = await db.get_build_by_id(build_id)
        if not build:
            await safe_answer(callback, "Сборка не найдена", show_alert=True)
            return
        data = await state.get_data()
        current_goal = data.get("current_goal", "games")
        avg_rating = await db.get_average_rating(build_id)
        has_access = await db.has_full_access(callback.from_user.id, callback.from_user.username or "")
        user_rating = await db.get_user_rating(callback.from_user.id, build_id)
        text = build_detail_text(build, avg_rating=avg_rating, has_access=has_access)
        back_callback = f"goal_back_{current_goal}"
        kb_detail = kb.build_detail_keyboard(
            build_id, build['price_rub'],
            back_callback=back_callback,
            has_access=has_access,
            user_rating=user_rating
        )
        if build['image_id']:
            try:
                await callback.message.delete()
                photo_msg = await callback.message.answer_photo(photo=build['image_id'], caption=text, parse_mode="HTML")
                await state.update_data(photo_msg_id=photo_msg.message_id)
                await callback.message.answer("⚙️ <b>Действия:</b>", parse_mode="HTML", reply_markup=kb_detail)
            except Exception:
                await callback.message.edit_text(text, parse_mode="HTML", reply_markup=kb_detail)
                await state.update_data(photo_msg_id=None)
        else:
            try:
                await callback.message.edit_text(text, parse_mode="HTML", reply_markup=kb_detail)
            except TelegramBadRequest:
                pass
            await state.update_data(photo_msg_id=None)
        await safe_answer(callback)

    @dp.callback_query(F.data.startswith("goal_back_"))
    async def back_to_builds(callback: types.CallbackQuery, state: FSMContext):
        goal = callback.data.split("_", 2)[-1]
        await state.update_data(current_goal=goal)
        builds = await db.get_builds_by_goal_sorted(goal)
        data = await state.get_data()
        photo_msg_id = data.get('photo_msg_id')
        if photo_msg_id:
            try:
                await bot.delete_message(callback.message.chat.id, photo_msg_id)
            except Exception:
                pass
        await state.update_data(photo_msg_id=None)
        try:
            await callback.message.delete()
        except TelegramBadRequest:
            pass
        goal_names = {"games": "🎮 Игровые сборки", "video": "🎬 Сборки для монтажа", "office": "📊 Офисные сборки"}
        title = goal_names.get(goal, "Сборки")
        if not builds:
            await callback.message.answer(f"<b>{title}</b>\n\nПока здесь ничего нет 😔", parse_mode="HTML", reply_markup=kb.goal_choice())
            await safe_answer(callback)
            return
        kb_current = kb.builds_list_keyboard(builds, goal)
        kb_current.inline_keyboard[-1][0].callback_data = "choose_goal"
        await callback.message.answer(f"<b>{title}</b>\n\nВыберите подходящий вариант:", parse_mode="HTML", reply_markup=kb_current)
        await safe_answer(callback)

    # ---------- Копирование комплектующих ----------
    @dp.callback_query(F.data.startswith("copy_components_"))
    async def copy_components(callback: types.CallbackQuery):
        build_id = int(callback.data.split("_")[2])
        build = await db.get_build_by_id(build_id)
        if not build:
            await safe_answer(callback, "Сборка не найдена", show_alert=True)
            return
        components = json.loads(build['components'])
        comp_list = "\n".join(f"  • {c}" for c in components)
        text = (
            f"🖥 <b>{build['name']}</b>\n"
            f"━━━━━━━━━━━━━━━━\n"
            f"💰 Цена: {build['price_rub']}₽\n"
            f"━━━━━━━━━━━━━━━━\n"
            f"🔧 <b>Комплектующие:</b>\n{comp_list}"
        )
        await callback.message.delete()
        await callback.message.answer(text, parse_mode="HTML", reply_markup=kb.main_menu())
        await safe_answer(callback, "✅ Список отправлен в чат")

    # ---------- Рейтинг ----------
    @dp.callback_query(F.data.startswith("rate_"))
    async def rate_build(callback: types.CallbackQuery):
        parts = callback.data.split("_")
        build_id = int(parts[1])
        rating = int(parts[2])
        user_id = callback.from_user.id
        current_rating = await db.get_user_rating(user_id, build_id)
        if current_rating == rating:
            await db.delete_user_rating(user_id, build_id)
            new_user_rating = None
            await safe_answer(callback, "Оценка сброшена", show_alert=True)
        else:
            await db.add_or_update_rating(user_id, build_id, rating)
            new_user_rating = rating
            avg = await db.get_average_rating(build_id)
            await safe_answer(callback, f"Ваша оценка: {'★' * rating}. Средний рейтинг: {avg}", show_alert=True)
        build = await db.get_build_by_id(build_id)
        if build:
            has_access = await db.has_full_access(user_id, callback.from_user.username or "")
            kb_detail = kb.build_detail_keyboard(
                build_id, build['price_rub'],
                back_callback=f"goal_back_games",
                has_access=has_access,
                user_rating=new_user_rating
            )
            try:
                await callback.message.edit_reply_markup(reply_markup=kb_detail)
            except TelegramBadRequest:
                pass

    # ---------- Админ-панель ----------
    @dp.message(Command("admin"))
    async def admin_panel(message: Message):
        if not is_admin(message.from_user.id):
            await message.answer("⛔ Доступ запрещен.")
            return
        await message.answer("⚙️ <b>Админ-панель</b>\n━━━━━━━━━━━━━━━━\nВыберите действие:", parse_mode="HTML", reply_markup=kb.admin_main())

    @dp.callback_query(F.data == "admin_menu")
    async def back_admin(callback: types.CallbackQuery):
        if not is_admin(callback.from_user.id):
            await safe_answer(callback, "Доступ запрещен", show_alert=True)
            return
        try:
            await callback.message.edit_text("⚙️ <b>Админ-панель</b>\n━━━━━━━━━━━━━━━━\nВыберите действие:", parse_mode="HTML", reply_markup=kb.admin_main())
        except TelegramBadRequest:
            pass
        await safe_answer(callback)

    @dp.callback_query(F.data == "admin_proposals")
    async def view_proposals(callback: types.CallbackQuery):
        if not is_admin(callback.from_user.id):
            await safe_answer(callback, "Доступ запрещен", show_alert=True)
            return
        props = await db.get_pending_proposals()
        if not props:
            try:
                await callback.message.edit_text("📋 <b>Предложения</b>\n\nНет новых предложений.", parse_mode="HTML", reply_markup=kb.admin_main())
            except TelegramBadRequest:
                pass
            await safe_answer(callback)
            return
        try:
            await callback.message.edit_text("📋 <b>Предложения пользователей</b>", parse_mode="HTML", reply_markup=kb.proposals_keyboard(props))
        except TelegramBadRequest:
            pass
        await safe_answer(callback)

    @dp.callback_query(F.data.startswith("prop_"))
    async def show_proposal(callback: types.CallbackQuery):
        prop_id = int(callback.data.split("_")[1])
        props = await db.get_pending_proposals()
        prop = next((p for p in props if p['id'] == prop_id), None)
        if not prop:
            await safe_answer(callback, "Не найдено", show_alert=True)
            return
        text = (
            f"📩 <b>Предложение #{prop['id']}</b>\n"
            f"━━━━━━━━━━━━━━━━\n"
            f"👤 От: @{prop['username']}\n"
            f"🎯 Цель: {prop['goal']}\n"
            f"✏️ Название: {prop['name']}\n"
            f"💰 Бюджет: {prop['budget_min']} – {prop['budget_max']}₽\n"
            f"━━━━━━━━━━━━━━━━\n"
            f"🔧 Комплектующие:\n{prop['components']}"
        )
        if prop['image_id']:
            try:
                await callback.message.delete()
                await callback.message.answer_photo(photo=prop['image_id'], caption=text, parse_mode="HTML")
                await callback.message.answer("⚙️ <b>Действия:</b>", parse_mode="HTML", reply_markup=kb.proposal_action(prop_id))
            except Exception:
                await callback.message.edit_text(text, parse_mode="HTML", reply_markup=kb.proposal_action(prop_id))
        else:
            try:
                await callback.message.edit_text(text, parse_mode="HTML", reply_markup=kb.proposal_action(prop_id))
            except TelegramBadRequest:
                pass
        await safe_answer(callback)

    @dp.callback_query(F.data.startswith("approve_"))
    async def approve_proposal(callback: types.CallbackQuery):
        if not is_admin(callback.from_user.id):
            await safe_answer(callback, "Доступ запрещен", show_alert=True)
            return
        prop_id = int(callback.data.split("_")[1])
        props = await db.get_pending_proposals()
        prop = next((p for p in props if p['id'] == prop_id), None)
        if not prop:
            await safe_answer(callback, "Не найдено", show_alert=True)
            return
        components_list = [line.strip() for line in prop['components'].split('\n') if line.strip()]
        components_json = json.dumps(components_list, ensure_ascii=False)
        await db.add_build(
            goal=prop['goal'],
            name=prop['name'],
            description="Пользовательская сборка",
            price=prop['budget_max'],
            fps=0,
            image_id=prop['image_id'],
            components=components_json
        )
        await db.update_proposal_status(prop_id, 'approved')
        if prop['user_id']:
            try:
                await bot.send_message(
                    prop['user_id'],
                    f"✅ <b>Ваша сборка одобрена!</b>\n\n"
                    f"🎯 Цель: {prop['goal']}\n"
                    f"✏️ Название: {prop['name']}\n"
                    f"💰 Бюджет: {prop['budget_min']} – {prop['budget_max']}₽\n\n"
                    f"Теперь она доступна в каталоге.",
                    parse_mode="HTML"
                )
            except Exception:
                pass
        try:
            await callback.message.edit_text("✅ Предложение одобрено и добавлено в сборки.", reply_markup=kb.admin_main())
        except TelegramBadRequest:
            pass
        await safe_answer(callback)

    @dp.callback_query(F.data.startswith("reject_"))
    async def reject_proposal_start(callback: types.CallbackQuery, state: FSMContext):
        if not is_admin(callback.from_user.id):
            await safe_answer(callback, "Доступ запрещен", show_alert=True)
            return
        prop_id = int(callback.data.split("_")[1])
        props = await db.get_pending_proposals()
        prop = next((p for p in props if p['id'] == prop_id), None)
        if not prop:
            await safe_answer(callback, "Не найдено", show_alert=True)
            return
        await state.update_data(
            reject_prop_id=prop_id,
            reject_user_id=prop['user_id'],
            reject_goal=prop['goal'],
            reject_name=prop['name'],
            reject_budget_min=prop['budget_min'],
            reject_budget_max=prop['budget_max'],
            reject_username=prop['username']
        )
        await state.set_state(AccessStates.waiting_for_reject_comment)
        await callback.message.edit_text(
            "📝 <b>Введите причину отклонения:</b>\n\n"
            "<i>Этот комментарий будет отправлен пользователю.</i>",
            parse_mode="HTML",
            reply_markup=kb.admin_main()
        )
        await safe_answer(callback)

    @dp.message(AccessStates.waiting_for_reject_comment, F.text)
    async def reject_proposal_with_comment(message: Message, state: FSMContext):
        if not is_admin(message.from_user.id):
            return
        data = await state.get_data()
        prop_id = data.get('reject_prop_id')
        user_id = data.get('reject_user_id')
        goal = data.get('reject_goal')
        name = data.get('reject_name')
        budget_min = data.get('reject_budget_min')
        budget_max = data.get('reject_budget_max')
        username = data.get('reject_username')
        comment = message.text.strip()
        await db.update_proposal_status(prop_id, 'rejected')
        if user_id:
            try:
                await message.bot.send_message(
                    user_id,
                    f"❌ <b>Ваша сборка отклонена</b>\n\n"
                    f"🎯 Цель: {goal}\n"
                    f"✏️ Название: {name}\n"
                    f"💰 Бюджет: {budget_min} – {budget_max}₽\n\n"
                    f"📝 <b>Комментарий администратора:</b>\n"
                    f"<i>{comment}</i>\n\n"
                    f"Вы можете предложить другой вариант, исправив замечания.",
                    parse_mode="HTML"
                )
            except Exception:
                pass
        await message.answer(f"❌ Предложение #{prop_id} отклонено. Пользователь @{username} уведомлён.", reply_markup=kb.admin_main())
        await state.clear()

    # ---------- Админ: добавление сборки ----------
    @dp.callback_query(F.data == "admin_addbuild")
    async def start_add_build(callback: types.CallbackQuery, state: FSMContext):
        if not is_admin(callback.from_user.id):
            await safe_answer(callback, "Доступ запрещен", show_alert=True)
            return
        await state.set_state(AddBuildStates.goal)
        await callback.message.edit_text("➕ <b>Добавление сборки</b>\n\nВыберите цель:", parse_mode="HTML", reply_markup=kb.goal_choice())
        await safe_answer(callback)

    @dp.callback_query(AddBuildStates.goal, F.data.startswith("goal_"))
    async def add_build_goal(callback: types.CallbackQuery, state: FSMContext):
        goal = callback.data.split("_")[1]
        await state.update_data(goal=goal)
        await state.set_state(AddBuildStates.name)
        await callback.message.edit_text("✏️ Введите название сборки:", reply_markup=None)
        await safe_answer(callback)

    @dp.message(AddBuildStates.name, F.text)
    async def add_build_name(message: Message, state: FSMContext):
        await state.update_data(name=message.text)
        await state.set_state(AddBuildStates.description)
        await message.answer("📝 Введите описание сборки:")

    @dp.message(AddBuildStates.description, F.text)
    async def add_build_desc(message: Message, state: FSMContext):
        await state.update_data(description=message.text)
        await state.set_state(AddBuildStates.price)
        await message.answer("💰 Введите цену сборки (в рублях):")

    @dp.message(AddBuildStates.price, F.text.regexp(r'\d+'))
    async def add_build_price(message: Message, state: FSMContext):
        await state.update_data(price=int(message.text))
        await state.set_state(AddBuildStates.fps)
        await message.answer("🎯 Введите примерный FPS (или 0, если не применимо):")

    @dp.message(AddBuildStates.fps, F.text.regexp(r'\d+'))
    async def add_build_fps(message: Message, state: FSMContext):
        await state.update_data(fps=int(message.text))
        await state.set_state(AddBuildStates.components)
        await message.answer("🔧 Перечислите комплектующие (каждый пункт с новой строки):")

    @dp.message(AddBuildStates.components, F.text)
    async def add_build_components(message: Message, state: FSMContext):
        await state.update_data(components=message.text)
        await state.set_state(AddBuildStates.photo)
        await message.answer("📸 Отправьте фото сборки (или /skip, чтобы пропустить).")

    @dp.message(AddBuildStates.photo, F.photo)
    async def add_build_photo(message: Message, state: FSMContext):
        photo_id = message.photo[-1].file_id
        data = await state.get_data()
        components_list = [line.strip() for line in data['components'].split('\n') if line.strip()]
        components_json = json.dumps(components_list, ensure_ascii=False)
        await db.add_build(goal=data['goal'], name=data['name'], description=data['description'], price=data['price'], fps=data.get('fps', 0), image_id=photo_id, components=components_json)
        await message.answer("✅ Сборка добавлена с фото!", reply_markup=kb.admin_main())
        await state.clear()

    @dp.message(AddBuildStates.photo, Command("skip"))
    async def add_build_skip_photo(message: Message, state: FSMContext):
        data = await state.get_data()
        components_list = [line.strip() for line in data['components'].split('\n') if line.strip()]
        components_json = json.dumps(components_list, ensure_ascii=False)
        await db.add_build(goal=data['goal'], name=data['name'], description=data['description'], price=data['price'], fps=data.get('fps', 0), image_id=None, components=components_json)
        await message.answer("✅ Сборка добавлена без фото.", reply_markup=kb.admin_main())
        await state.clear()

    # ---------- Админ: редактирование/удаление ----------
    @dp.callback_query(F.data == "admin_listbuilds")
    async def admin_list_builds(callback: types.CallbackQuery):
        if not is_admin(callback.from_user.id):
            await safe_answer(callback, "Доступ запрещен", show_alert=True)
            return
        builds = await db.get_all_builds()
        if not builds:
            try:
                await callback.message.edit_text("✏️ <b>Редактирование</b>\n\nСборок пока нет.", parse_mode="HTML", reply_markup=kb.admin_main())
            except TelegramBadRequest:
                pass
            await safe_answer(callback)
            return
        kb_list = kb.admin_builds_list(builds)
        try:
            await callback.message.edit_text("✏️ <b>Выберите сборку для редактирования:</b>", parse_mode="HTML", reply_markup=kb_list)
        except TelegramBadRequest:
            pass
        await safe_answer(callback)

    @dp.callback_query(F.data.startswith("adminedit_"))
    async def admin_edit_build(callback: types.CallbackQuery):
        build_id = int(callback.data.split("_")[1])
        build = await db.get_build_by_id(build_id)
        if not build:
            await safe_answer(callback, "Сборка не найдена", show_alert=True)
            return
        text = build_detail_text(build, has_access=True)
        kb_edit = kb.build_edit_actions(build_id)
        if build['image_id']:
            try:
                await callback.message.delete()
                await callback.message.answer_photo(photo=build['image_id'], caption=text, parse_mode="HTML")
                await callback.message.answer("⚙️ <b>Действия со сборкой:</b>", parse_mode="HTML", reply_markup=kb_edit)
            except:
                await callback.message.edit_text(text, parse_mode="HTML", reply_markup=kb_edit)
        else:
            try:
                await callback.message.edit_text(text, parse_mode="HTML", reply_markup=kb_edit)
            except TelegramBadRequest:
                pass
        await safe_answer(callback)

    @dp.callback_query(F.data.startswith("editfield_"))
    async def edit_field_start(callback: types.CallbackQuery, state: FSMContext):
        parts = callback.data.split("_")
        field = parts[1]
        build_id = int(parts[2])
        await state.update_data(build_id=build_id, field=field)
        prompts = {
            "name": "✏️ Введите новое название:",
            "desc": "📝 Введите новое описание:",
            "price": "💰 Введите новую цену (в рублях):",
            "fps": "🎯 Введите новое значение FPS:",
            "comp": "🔧 Перечислите новые комплектующие (каждый пункт с новой строки):",
            "photo": "📸 Отправьте новое фото (или /skip для удаления текущего)."
        }
        await state.set_state(EditBuildStates.waiting_for_value)
        try:
            await callback.message.edit_text(prompts[field], reply_markup=None)
        except TelegramBadRequest:
            pass
        await safe_answer(callback)

    @dp.message(EditBuildStates.waiting_for_value, F.text)
    async def edit_field_value(message: Message, state: FSMContext):
        data = await state.get_data()
        build_id = data['build_id']
        field = data['field']
        new_value = message.text.strip()
        update_data = {}
        if field == "name":
            update_data['name'] = new_value
        elif field == "desc":
            update_data['description'] = new_value
        elif field == "price":
            if new_value.isdigit():
                update_data['price_rub'] = int(new_value)
            else:
                await message.answer("❌ Цена должна быть числом. Повторите ввод.")
                return
        elif field == "fps":
            if new_value.isdigit():
                update_data['fps_estimate'] = int(new_value)
            else:
                await message.answer("❌ FPS должно быть числом.")
                return
        elif field == "comp":
            components_list = [line.strip() for line in new_value.split('\n') if line.strip()]
            update_data['components'] = json.dumps(components_list, ensure_ascii=False)
        await db.update_build(build_id, **update_data)
        await message.answer("✅ Сборка обновлена.", reply_markup=kb.admin_main())
        await state.clear()

    @dp.message(EditBuildStates.waiting_for_value, F.photo)
    async def edit_field_photo(message: Message, state: FSMContext):
        data = await state.get_data()
        if data['field'] != 'photo':
            await message.answer("❌ Ожидалось фото. Отправьте фото или используйте /skip.")
            return
        photo_id = message.photo[-1].file_id
        await db.update_build(data['build_id'], image_id=photo_id)
        await message.answer("✅ Фото обновлено.", reply_markup=kb.admin_main())
        await state.clear()

    @dp.message(EditBuildStates.waiting_for_value, Command("skip"))
    async def edit_skip_photo(message: Message, state: FSMContext):
        data = await state.get_data()
        if data['field'] == 'photo':
            await db.update_build(data['build_id'], image_id=None)
            await message.answer("✅ Фото удалено.", reply_markup=kb.admin_main())
            await state.clear()
        else:
            await message.answer("❌ Команда /skip доступна только при загрузке фото.")

    # Удаление сборки
    @dp.callback_query(F.data.startswith("deletebuild_"))
    async def delete_build_confirm(callback: types.CallbackQuery):
        build_id = int(callback.data.split("_")[1])
        try:
            await callback.message.edit_text("⚠️ <b>Вы уверены, что хотите удалить эту сборку?</b>", parse_mode="HTML", reply_markup=kb.confirm_delete(build_id))
        except TelegramBadRequest:
            pass
        await safe_answer(callback)

    @dp.callback_query(F.data.startswith("confirmdelete_"))
    async def delete_build_execute(callback: types.CallbackQuery):
        build_id = int(callback.data.split("_")[1])
        await db.delete_build(build_id)
        try:
            await callback.message.edit_text("✅ Сборка удалена.", reply_markup=kb.admin_main())
        except TelegramBadRequest:
            pass
        await safe_answer(callback)

    # ---------- Админ: управление доступом ----------
    @dp.callback_query(F.data == "admin_access")
    async def admin_access_menu(callback: types.CallbackQuery):
        if not is_admin(callback.from_user.id):
            await safe_answer(callback, "Доступ запрещен", show_alert=True)
            return
        await callback.message.edit_text("🔑 <b>Управление доступом</b>\n━━━━━━━━━━━━━━━━\nВыберите действие:", parse_mode="HTML", reply_markup=kb.admin_access_keyboard())
        await safe_answer(callback)

    @dp.callback_query(F.data == "admin_access_list")
    async def admin_access_list(callback: types.CallbackQuery):
        if not is_admin(callback.from_user.id):
            await safe_answer(callback, "Доступ запрещен", show_alert=True)
            return
        users = await db.get_full_access_users()
        if not users:
            text = "🔑 <b>Список доступов</b>\n\nПока никто не получил доступ."
        else:
            text = "🔑 <b>Список доступов</b>\n━━━━━━━━━━━━━━━━\n"
            for u in users:
                text += f"• @{u['username']} (ID: {u['user_id']})\n"
        await callback.message.edit_text(text, parse_mode="HTML", reply_markup=kb.admin_access_keyboard())
        await safe_answer(callback)

    @dp.callback_query(F.data == "admin_access_add")
    async def admin_access_add(callback: types.CallbackQuery, state: FSMContext):
        if not is_admin(callback.from_user.id):
            await safe_answer(callback, "Доступ запрещен", show_alert=True)
            return
        await state.set_state(AccessStates.waiting_for_username_add)
        await callback.message.edit_text("➕ <b>Добавить доступ</b>\n\nВведите username пользователя (без @):", parse_mode="HTML", reply_markup=kb.admin_access_keyboard())
        await safe_answer(callback)

    @dp.message(AccessStates.waiting_for_username_add, F.text)
    async def admin_access_add_username(message: Message, state: FSMContext):
        if not is_admin(message.from_user.id):
            return
        username = message.text.strip().replace("@", "")
        await db.activate_full_access(0, username)
        await message.answer(f"✅ Доступ для @{username} активирован.", reply_markup=kb.admin_main())
        await state.clear()

    @dp.callback_query(F.data == "admin_access_remove")
    async def admin_access_remove(callback: types.CallbackQuery, state: FSMContext):
        if not is_admin(callback.from_user.id):
            await safe_answer(callback, "Доступ запрещен", show_alert=True)
            return
        await state.set_state(AccessStates.waiting_for_username_remove)
        await callback.message.edit_text("🗑 <b>Удалить доступ</b>\n\nВведите username пользователя (без @):", parse_mode="HTML", reply_markup=kb.admin_access_keyboard())
        await safe_answer(callback)

    @dp.message(AccessStates.waiting_for_username_remove, F.text)
    async def admin_access_remove_username(message: Message, state: FSMContext):
        if not is_admin(message.from_user.id):
            return
        username = message.text.strip().replace("@", "")
        await db.deactivate_full_access(username)
        await message.answer(f"❌ Доступ для @{username} удалён.", reply_markup=kb.admin_main())
        await state.clear()

    # ---------- Админ-статистика ----------
    @dp.callback_query(F.data == "admin_stats")
    async def admin_stats(callback: types.CallbackQuery):
        if not is_admin(callback.from_user.id):
            await safe_answer(callback, "Доступ запрещен", show_alert=True)
            return
        stats = await db.get_admin_stats()
        text = (
            "📈 <b>Статистика бота</b>\n"
            "━━━━━━━━━━━━━━━━\n"
            f"🖥 Сборок в каталоге: <b>{stats['total_builds']}</b>\n"
            f"📩 Ожидают проверки: <b>{stats['total_proposals']}</b>\n"
            f"🔓 Активных доступов: <b>{stats['total_orders']}</b>\n"
            f"👥 Пользователей с доступом: <b>{stats['unique_buyers']}</b>\n"
            f"💰 Выручка: <b>{stats['total_revenue']}₽</b>\n"
            "━━━━━━━━━━━━━━━━"
        )
        try:
            await callback.message.edit_text(text, parse_mode="HTML", reply_markup=kb.admin_main())
        except TelegramBadRequest:
            pass
        await safe_answer(callback)

    # ---------------------------------------------------------
    await db.init_db()

    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()
    try:
        loop.add_signal_handler(signal.SIGINT, stop_event.set)
        loop.add_signal_handler(signal.SIGTERM, stop_event.set)
    except NotImplementedError:
        pass

    polling_task = asyncio.create_task(dp.start_polling(bot))
    await stop_event.wait()
    polling_task.cancel()
    try:
        await polling_task
    except asyncio.CancelledError:
        pass

    await bot.session.close()
    logging.info("Бот остановлен.")

if __name__ == "__main__":
    import sys
    if sys.platform == 'win32':
        asyncio.run(main(), loop_factory=asyncio.SelectorEventLoop)
    else:
        asyncio.run(main())