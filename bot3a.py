import os
import re
import time
import asyncio
import logging
import motor.motor_asyncio
from datetime import datetime, date
from pyrogram import Client, filters, __version__
from pyrogram.types import Message, InlineKeyboardButton, InlineKeyboardMarkup, CallbackQuery
from pyrogram.errors import FloodWait
import math

# ================================
# CONFIGURATION
# ================================
class Config:
    # API Credentials
    API_ID = int(os.environ.get("API_ID", "25775944"))
    API_HASH = os.environ.get("API_HASH", "217e861ebca9da0dd4c17b1abf92636c")
    BOT_TOKEN = os.environ.get("BOT_TOKEN", "8595129680:AAFQJNrsgUpgz6pf3r2uuIGGPfZ4IMI5HGY")
    
    # Database
    DB_NAME = os.environ.get("DB_NAME", "Filex")
    DB_URL = os.environ.get("DB_URL", "mongodb+srv://Filex:Guddu8972771037@cluster0.er3kfsr.mongodb.net/?retryWrites=true&w=majority&appName=Cluster0")
    
    # Admin
    ADMIN = [int(admin) for admin in os.environ.get("ADMIN", "1869817167").split(",")]
    
    # Other Configs
    START_PIC = os.environ.get("START_PIC", "https://graph.org/file/29a3acbbab9de5f45a5fe.jpg")
    WEBHOOK = os.environ.get("WEBHOOK", "False").lower() == "true"
    PORT = int(os.environ.get("PORT", "8080"))

# ================================
# TEXT MESSAGES
# ================================
class Txt:
    START_TXT = """<b>ʜᴇʏ! {}  

» ɪ ᴀᴍ ᴀᴅᴠᴀɴᴄᴇᴅ ʀᴇɴᴀᴍᴇ ʙᴏᴛ! ᴡʜɪᴄʜ ᴄᴀɴ ᴀᴜᴛᴏʀᴇɴᴀᴍᴇ ʏᴏᴜʀ ғɪʟᴇs ᴡɪᴛʜ ᴄᴜsᴛᴏᴍ ᴄᴀᴘᴛɪᴏɴ ᴀɴᴅ ᴛʜᴜᴍʙɴᴀɪʟ</b>"""
    
    FILE_NAME_TXT = """<b>» <u>sᴇᴛᴜᴘ ᴀᴜᴛᴏ ʀᴇɴᴀᴍᴇ ғᴏʀᴍᴀᴛ</u></b>

<b>ᴠᴀʀɪᴀʙʟᴇꜱ :</b>
➲ ᴇᴘɪꜱᴏᴅᴇ - ᴛᴏ ʀᴇᴘʟᴀᴄᴇ ᴇᴘɪꜱᴏᴅᴇ ɴᴜᴍʙᴇʀ  
➲ ꜱᴇᴀꜱᴏɴ - ᴛᴏ ʀᴇᴘʟᴀᴄᴇ ꜱᴇᴀꜱᴏɴ ɴᴜᴍʙᴇʀ  
➲ ǫᴜᴀʟɪᴛʏ - ᴛᴏ ʀᴇᴘʟᴀᴄᴇ ǫᴜᴀʟɪᴛʏ  

<b>‣ ꜰᴏʀ ᴇx:- </b> `/autorename Oᴠᴇʀғʟᴏᴡ [Sseason Eepisode] - [Dual] quality`"""
    
    ABOUT_TXT = """<b>❍ ᴍʏ ɴᴀᴍᴇ : Auto Rename Bot
❍ ᴅᴇᴠᴇʟᴏᴩᴇʀ : Rajat Nayek
❍ ʟᴀɴɢᴜᴀɢᴇ : Python
❍ ᴅᴀᴛᴀʙᴀꜱᴇ : MongoDB</b>"""

    THUMBNAIL_TXT = """<b><u>» ᴛᴏ ꜱᴇᴛ ᴄᴜꜱᴛᴏᴍ ᴛʜᴜᴍʙɴᴀɪʟ</u></b>
    
➲ Send any photo to automatically set it as thumbnail
➲ /del_thumb: Delete your old thumbnail
➲ /view_thumb: View your current thumbnail"""

    CAPTION_TXT = """<b><u>» ᴛᴏ ꜱᴇᴛ ᴄᴜꜱᴛᴏᴍ ᴄᴀᴘᴛɪᴏɴ</u></b>
    
<b>ᴠᴀʀɪᴀʙʟᴇꜱ :</b>         
ꜱɪᴢᴇ: {filesize}
ꜰɪʟᴇɴᴀᴍᴇ: {filename}

➲ /set_caption: Set a custom caption
➲ /see_caption: View your custom caption
➲ /del_caption: Delete your custom caption

» ꜰᴏʀ ᴇx:- /set_caption File: {filename} | Size: {filesize}"""

    PROGRESS_BAR = """\n
<b>» Size</b> : {1} | {2}
<b>» Done</b> : {0}%
<b>» Speed</b> : {3}/s
<b>» ETA</b> : {4} """

    HELP_TXT = """<b>ʜᴇʀᴇ ɪꜱ ʜᴇʟᴘ ᴍᴇɴᴜ ɪᴍᴘᴏʀᴛᴀɴᴛ ᴄᴏᴍᴍᴀɴᴅꜱ:

➲ /autorename: Auto rename your files
➲ /set_caption: Set custom caption
➲ /metadata: Turn on/off metadata
➲ /help: Get help</b>"""

# ================================
# DATABASE
# ================================
class Database:
    def __init__(self, uri, database_name):
        self._client = motor.motor_asyncio.AsyncIOMotorClient(uri)
        self.db = self._client[database_name]
        self.col = self.db.user

    def new_user(self, id):
        return {
            "_id": int(id),
            "join_date": date.today().isoformat(),
            "file_id": None,
            "caption": None,
            "metadata": True,
            "format_template": None,
            "title": "Renamed by Auto Rename Bot",
            "author": "@AutoRenameBot",
            "artist": "@AutoRenameBot",
            "audio": "By Auto Rename Bot",
            "subtitle": "By Auto Rename Bot",
            "video": "Renamed by Auto Rename Bot"
        }

    async def add_user(self, id):
        if not await self.is_user_exist(id):
            user = self.new_user(id)
            await self.col.insert_one(user)

    async def is_user_exist(self, id):
        user = await self.col.find_one({"_id": int(id)})
        return bool(user)

    async def total_users_count(self):
        return await self.col.count_documents({})

    async def set_thumbnail(self, id, file_id):
        await self.col.update_one({"_id": int(id)}, {"$set": {"file_id": file_id}})

    async def get_thumbnail(self, id):
        user = await self.col.find_one({"_id": int(id)})
        return user.get("file_id", None) if user else None

    async def set_caption(self, id, caption):
        await self.col.update_one({"_id": int(id)}, {"$set": {"caption": caption}})

    async def get_caption(self, id):
        user = await self.col.find_one({"_id": int(id)})
        return user.get("caption", None) if user else None

    async def set_format_template(self, id, format_template):
        await self.col.update_one({"_id": int(id)}, {"$set": {"format_template": format_template}})

    async def get_format_template(self, id):
        user = await self.col.find_one({"_id": int(id)})
        return user.get("format_template", None) if user else None

    async def get_metadata(self, user_id):
        user = await self.col.find_one({'_id': int(user_id)})
        return user.get('metadata', True) if user else True

    async def set_metadata(self, user_id, metadata):
        await self.col.update_one({'_id': int(user_id)}, {'$set': {'metadata': metadata}})

    async def get_title(self, user_id):
        user = await self.col.find_one({'_id': int(user_id)})
        return user.get('title', 'Renamed by Auto Rename Bot') if user else 'Renamed by Auto Rename Bot'

    async def set_title(self, user_id, title):
        await self.col.update_one({'_id': int(user_id)}, {'$set': {'title': title}})

# Initialize Database
db = Database(Config.DB_URL, Config.DB_NAME)

# ================================
# UTILITY FUNCTIONS
# ================================
def humanbytes(size):
    if not size:
        return "0 B"
    power = 2**10
    n = 0
    units = {0: 'B', 1: 'KB', 2: 'MB', 3: 'GB', 4: 'TB'}
    while size > power and n < 4:
        size /= power
        n += 1
    return f"{round(size, 2)} {units.get(n, 'B')}"

async def progress_for_pyrogram(current, total, ud_type, message, start):
    now = time.time()
    diff = now - start
    if round(diff % 5.00) == 0 or current == total:
        percentage = current * 100 / total if total > 0 else 0
        speed = current / diff if diff > 0 else 0
        elapsed_time = round(diff) * 1000
        
        progress = "".join(["■" for _ in range(min(20, int(percentage / 5)))]) + \
                   "".join(["□" for _ in range(20 - min(20, int(percentage / 5)))])
        
        tmp = f"\n\n{progress}\n<b>» Size: {humanbytes(current)} | {humanbytes(total)}</b>\n<b>» Done: {round(percentage, 2)}%</b>\n<b>» Speed: {humanbytes(speed)}/s</b>"
        
        try:
            await message.edit(f"{ud_type}{tmp}")
        except:
            pass

# ================================
# BOT INITIALIZATION
# ================================
app = Client(
    "AutoRenameBot",
    api_id=Config.API_ID,
    api_hash=Config.API_HASH,
    bot_token=Config.BOT_TOKEN,
    workers=50,
    sleep_threshold=15,
)

# ================================
# START & HELP HANDLERS
# ================================
@app.on_message(filters.private & filters.command("start"))
async def start_command(client, message):
    user_id = message.from_user.id
    await db.add_user(user_id)
    
    buttons = InlineKeyboardMarkup([
        [InlineKeyboardButton("• ᴍʏ ᴀʟʟ ᴄᴏᴍᴍᴀɴᴅs •", callback_data='help')],
        [InlineKeyboardButton('• ᴀʙᴏᴜᴛ', callback_data='about')],
        [InlineKeyboardButton('• ᴅᴇᴠᴇʟᴏᴘᴇʀ', url='https://t.me/rajat_nayek')]
    ])
    
    await message.reply_photo(
        photo=Config.START_PIC,
        caption=Txt.START_TXT.format(message.from_user.mention),
        reply_markup=buttons
    )

@app.on_message(filters.private & filters.command("help"))
async def help_command(client, message):
    buttons = InlineKeyboardMarkup([
        [InlineKeyboardButton("• ᴀᴜᴛᴏ ʀᴇɴᴀᴍᴇ ғᴏʀᴍᴀᴛ •", callback_data='file_names')],
        [InlineKeyboardButton('• ᴛʜᴜᴍʙɴᴀɪʟ', callback_data='thumbnail'), 
         InlineKeyboardButton('ᴄᴀᴘᴛɪᴏɴ •', callback_data='caption')],
        [InlineKeyboardButton('• ᴍᴇᴛᴀᴅᴀᴛᴀ', callback_data='meta')],
        [InlineKeyboardButton('• ʜᴏᴍᴇ', callback_data='home')]
    ])
    await message.reply_text(Txt.HELP_TXT, reply_markup=buttons)

# ================================
# CALLBACK HANDLERS
# ================================
@app.on_callback_query()
async def callback_handler(client, query):
    data = query.data
    
    if data == "home":
        buttons = InlineKeyboardMarkup([
            [InlineKeyboardButton("• ᴍʏ ᴀʟʟ ᴄᴏᴍᴍᴀɴᴅs •", callback_data='help')],
            [InlineKeyboardButton('• ᴀʙᴏᴜᴛ', callback_data='about')],
            [InlineKeyboardButton('• ᴅᴇᴠᴇʟᴏᴘᴇʀ', url='https://t.me/rajat_nayek')]
        ])
        await query.message.edit_text(
            Txt.START_TXT.format(query.from_user.mention),
            reply_markup=buttons
        )
    
    elif data == "help":
        buttons = InlineKeyboardMarkup([
            [InlineKeyboardButton("• ᴀᴜᴛᴏ ʀᴇɴᴀᴍᴇ ғᴏʀᴍᴀᴛ •", callback_data='file_names')],
            [InlineKeyboardButton('• ᴛʜᴜᴍʙɴᴀɪʟ', callback_data='thumbnail'), 
             InlineKeyboardButton('ᴄᴀᴘᴛɪᴏɴ •', callback_data='caption')],
            [InlineKeyboardButton('• ᴍᴇᴛᴀᴅᴀᴛᴀ', callback_data='meta')],
            [InlineKeyboardButton('• ʜᴏᴍᴇ', callback_data='home')]
        ])
        await query.message.edit_text(Txt.HELP_TXT, reply_markup=buttons)
    
    elif data == "file_names":
        await query.message.edit_text(Txt.FILE_NAME_TXT, reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("• ʙᴀᴄᴋ •", callback_data="help")]
        ]))
    
    elif data == "thumbnail":
        await query.message.edit_text(Txt.THUMBNAIL_TXT, reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("• ʙᴀᴄᴋ •", callback_data="help")]
        ]))
    
    elif data == "caption":
        await query.message.edit_text(Txt.CAPTION_TXT, reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("• ʙᴀᴄᴋ •", callback_data="help")]
        ]))
    
    elif data == "meta":
        await query.message.edit_text("**Metadata Settings:**\n\nUse /metadata to turn on/off metadata\nUse /settitle to set title", reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("• ʙᴀᴄᴋ •", callback_data="help")]
        ]))
    
    elif data == "about":
        await query.message.edit_text(Txt.ABOUT_TXT, reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("• ʙᴀᴄᴋ •", callback_data="home")]
        ]))
    
    elif data == "close":
        try:
            await query.message.delete()
        except:
            pass

# ================================
# THUMBNAIL & CAPTION HANDLERS
# ================================
@app.on_message(filters.private & filters.command("set_caption"))
async def set_caption(client, message):
    if len(message.command) < 2:
        return await message.reply_text("**Usage:** `/set_caption Your Caption Here`\n\n**Example:** `/set_caption File: {filename} | Size: {filesize}`")
    caption = message.text.split(" ", 1)[1]
    await db.set_caption(message.from_user.id, caption)
    await message.reply_text("**Caption Saved Successfully ✅**")

@app.on_message(filters.private & filters.command("del_caption"))
async def delete_caption(client, message):
    await db.set_caption(message.from_user.id, None)
    await message.reply_text("**Caption Deleted Successfully 🗑️**")

@app.on_message(filters.private & filters.command(["see_caption", "view_caption"]))
async def see_caption(client, message):
    caption = await db.get_caption(message.from_user.id)
    if caption:
        await message.reply_text(f"**Your Caption:**\n\n`{caption}`")
    else:
        await message.reply_text("**No Caption Set ❌**")

@app.on_message(filters.private & filters.command(["view_thumb", "viewthumb"]))
async def view_thumb(client, message):
    thumb = await db.get_thumbnail(message.from_user.id)
    if thumb:
        await client.send_photo(message.chat.id, thumb)
    else:
        await message.reply_text("**No Thumbnail Set ❌**")

@app.on_message(filters.private & filters.command(["del_thumb", "delthumb"]))
async def delete_thumb(client, message):
    await db.set_thumbnail(message.from_user.id, None)
    await message.reply_text("**Thumbnail Deleted Successfully 🗑️**")

@app.on_message(filters.private & filters.photo)
async def save_thumb(client, message):
    await db.set_thumbnail(message.from_user.id, message.photo.file_id)
    await message.reply_text("**Thumbnail Saved Successfully ✅**")

# ================================
# METADATA HANDLERS
# ================================
@app.on_message(filters.private & filters.command("metadata"))
async def metadata_toggle(client, message):
    current = await db.get_metadata(message.from_user.id)
    new_status = not current
    await db.set_metadata(message.from_user.id, new_status)
    await message.reply_text(f"**Metadata {'Enabled' if new_status else 'Disabled'} ✅**")

@app.on_message(filters.private & filters.command("settitle"))
async def set_title(client, message):
    if len(message.command) < 2:
        return await message.reply_text("**Usage:** `/settitle Your Title Here`")
    title = message.text.split(" ", 1)[1]
    await db.set_title(message.from_user.id, title)
    await message.reply_text("**Title Saved Successfully ✅**")

# ================================
# AUTO RENAME HANDLER
# ================================
@app.on_message(filters.private & filters.command("autorename"))
async def set_autorename(client, message):
    if len(message.command) < 2:
        return await message.reply_text("**Usage:** `/autorename Your Format Here`\n\n**Example:** `/autorename Series [S{season}E{episode}] - {quality}`\n\n**Variables:** {season}, {episode}, {quality}, {filename}, {filesize}")
    
    format_template = message.text.split(" ", 1)[1]
    await db.set_format_template(message.from_user.id, format_template)
    
    await message.reply_text(f"**✅ Auto Rename Format Set Successfully!**\n\n**Your Format:** `{format_template}`\n\nNow send any file (document/video/audio) to rename it automatically.")

# ================================
# FILE RENAMING HANDLER
# ================================
@app.on_message(filters.private & (filters.document | filters.video | filters.audio))
async def auto_rename_files(client, message):
    user_id = message.from_user.id
    
    # Get format template
    format_template = await db.get_format_template(user_id)
    if not format_template:
        return await message.reply_text("**⚠️ Please set auto rename format first using** `/autorename`\n\nExample: `/autorename Series [S{season}E{episode}] - {quality}`")
    
    # Get file info
    if message.document:
        file_id = message.document.file_id
        original_name = message.document.file_name or "file"
        file_size = message.document.file_size
        file_type = "document"
    elif message.video:
        file_id = message.video.file_id
        original_name = message.video.file_name or "video"
        file_size = message.video.file_size
        file_type = "video"
    elif message.audio:
        file_id = message.audio.file_id
        original_name = message.audio.file_name or "audio"
        file_size = message.audio.file_size
        file_type = "audio"
    else:
        return
    
    # Extract season and episode
    season = episode = quality = None
    
    # Try to extract season and episode patterns
    season_match = re.search(r'S(\d+)', original_name, re.IGNORECASE)
    episode_match = re.search(r'E(\d+)', original_name, re.IGNORECASE)
    
    if season_match:
        season = season_match.group(1)
    if episode_match:
        episode = episode_match.group(1)
    
    # Extract quality
    quality_match = re.search(r'(\d{3,4}p|720p|1080p|4k|HD|hd)', original_name, re.IGNORECASE)
    if quality_match:
        quality = quality_match.group(1).upper()
    
    # Create new filename
    new_name = format_template
    
    # Replace variables
    replacements = {
        '{season}': season or 'XX',
        '{episode}': episode or 'XX',
        '{quality}': quality or 'HD',
        '{Season}': season or 'XX',
        '{Episode}': episode or 'XX',
        '{Quality}': quality or 'HD',
        '{filename}': original_name,
        '{filesize}': humanbytes(file_size)
    }
    
    for placeholder, value in replacements.items():
        new_name = new_name.replace(placeholder, str(value))
    
    # Add extension
    if "." in original_name:
        ext = original_name.split(".")[-1]
        if len(ext) <= 5:
            new_name = f"{new_name}.{ext}"
    else:
        if file_type == "video":
            new_name += ".mp4"
        elif file_type == "audio":
            new_name += ".mp3"
        else:
            new_name += ".mkv"
    
    # Clean filename
    new_name = "".join(c for c in new_name if c.isalnum() or c in " .-_[](){}")
    new_name = new_name.strip()
    
    # Download file
    msg = await message.reply_text("**📥 Downloading...**")
    
    # Create downloads directory if not exists
    os.makedirs("downloads", exist_ok=True)
    
    try:
        file_path = await client.download_media(
            message,
            file_name=f"downloads/{new_name}",
            progress=progress_for_pyrogram,
            progress_args=("📥 Downloading...", msg, time.time())
        )
    except Exception as e:
        await msg.edit(f"**❌ Download Failed:** `{str(e)}`")
        return
    
    await msg.edit("**🔄 Processing...**")
    
    # Get caption
    caption = await db.get_caption(user_id) or ""
    if caption:
        caption = caption.replace("{filename}", new_name)
        caption = caption.replace("{filesize}", humanbytes(file_size))
        caption = caption.replace("{season}", season or "XX")
        caption = caption.replace("{episode}", episode or "XX")
        caption = caption.replace("{quality}", quality or "HD")
    else:
        caption = f"**{new_name}**\n\n📦 Size: {humanbytes(file_size)}"
    
    # Get thumbnail
    thumb = await db.get_thumbnail(user_id)
    
    # Upload renamed file
    await msg.edit("**📤 Uploading...**")
    
    try:
        if file_type == "document":
            await client.send_document(
                chat_id=message.chat.id,
                document=file_path,
                caption=caption[:1024],
                thumb=thumb,
                file_name=new_name,
                progress=progress_for_pyrogram,
                progress_args=("📤 Uploading...", msg, time.time())
            )
        elif file_type == "video":
            await client.send_video(
                chat_id=message.chat.id,
                video=file_path,
                caption=caption[:1024],
                thumb=thumb,
                progress=progress_for_pyrogram,
                progress_args=("📤 Uploading...", msg, time.time())
            )
        elif file_type == "audio":
            await client.send_audio(
                chat_id=message.chat.id,
                audio=file_path,
                caption=caption[:1024],
                thumb=thumb,
                progress=progress_for_pyrogram,
                progress_args=("📤 Uploading...", msg, time.time())
            )
        
        await msg.delete()
        
        # Cleanup
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
        except:
            pass
            
    except Exception as e:
        await msg.edit(f"**❌ Upload Failed:** `{str(e)}`")
        # Cleanup on error
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
        except:
            pass

# ================================
# ADMIN COMMANDS
# ================================
@app.on_message(filters.command("stats") & filters.user(Config.ADMIN))
async def stats_command(client, message):
    total_users = await db.total_users_count()
    await message.reply_text(f"**📊 Bot Statistics:**\n\n👥 Total Users: `{total_users}`")

# ================================
# MAIN ENTRY POINT
# ================================
if __name__ == "__main__":
    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Create necessary directories
    os.makedirs("downloads", exist_ok=True)
    
    # Start the bot
    print("=" * 50)
    print("🤖 AMD AUTO FILE RENAMING BOT")
    print("=" * 50)
    print("Bot is starting...")
    
    app.run()