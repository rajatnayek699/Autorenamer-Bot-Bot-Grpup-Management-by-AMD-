#!/usr/bin/env python3
"""
Auto Rename Bot - Fixed Version with Working Metadata & Queue
"""

import os
import re
import sys
import time
import json
import math
import asyncio
import logging
import datetime
import shutil
import subprocess
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional
from collections import deque
from dotenv import load_dotenv
from PIL import Image
import motor.motor_asyncio
from pyrogram import Client, filters, __version__, idle
from pyrogram.types import (
    Message, InlineKeyboardButton, InlineKeyboardMarkup, 
    CallbackQuery
)
from pyrogram.errors import FloodWait, BadRequest, MessageIdInvalid, QueryIdInvalid

# Load environment variables
load_dotenv()

# ==================== CONFIGURATION ====================
class Config:
    API_ID = int(os.getenv("API_ID", "25775944"))
    API_HASH = os.getenv("API_HASH", "217e861ebca9da0dd4c17b1abf92636c"))
    BOT_TOKEN = os.getenv("BOT_TOKEN", "7750507797:AAFT5QgxqdKnqDBu_2ZkjFxo9u5fBNOF5qY"))
    ADMIN = [int(admin) for admin in os.getenv("ADMIN", "1869817167,1833881094").split(",")]
    DB_URL = os.getenv("DB_URL", "mongodb+srv://Filex:Guddu8972771037@cluster0.er3kfsr.mongodb.net/?retryWrites=true&w=majority&appName=Cluster0"))
    DB_NAME = os.getenv("DB_NAME", "Filex"))
    LOG_CHANNEL = int(os.getenv("LOG_CHANNEL", "-1002795055491"))
    START_PIC = os.getenv("START_PIC", "https://graph.org/file/29a3acbbab9de5f45a5fe.jpg")
    BOT_UPTIME = time.time()
    # Performance settings
    CHUNK_SIZE = 4096  # Smaller chunks for better handling
    MAX_RETRIES = 3
    TIMEOUT_SECONDS = 300

class Txt:
    START_TXT = """<b>ʜᴇʏ! {}  

» ɪ ᴀᴍ ᴀᴅᴠᴀɴᴄᴇᴅ ʀᴇɴᴀᴍᴇ ʙᴏᴛ! ᴡʜɪᴄʜ ᴄᴀɴ ᴀᴜᴛᴏʀᴇɴᴀᴍᴇ ʏᴏᴜʀ ғɪʟᴇs ᴡɪᴛʜ ᴄᴜsᴛᴏᴍ ᴄᴀᴘᴛɪᴏɴ ᴀɴᴅ ᴛʜᴜᴍʙɴᴀɪʟ ᴀɴᴅ ᴀʟsᴏ sᴇǫᴜᴇɴᴄᴇ ᴛʜᴇᴍ ᴘᴇʀғᴇᴄᴛʟʏ</b>"""
    
    HELP_TXT = """<b>📚 Available Commands:</b>

<b>⚙️ Setup Commands:</b>
• /autorename [format] - Set auto rename format
• /set_caption [caption] - Set custom caption
• /settitle [title] - Set metadata title
• /setauthor [author] - Set metadata author
• /setartist [artist] - Set metadata artist
• /setaudio [audio] - Set audio metadata
• /setsubtitle [subtitle] - Set subtitle metadata
• /setvideo [video] - Set video metadata
• /thumbnail - Set thumbnail from replied photo

<b>📊 View Commands:</b>
• /view_caption - View your caption
• /view_thumb - View your thumbnail
• /showmetadata - Show metadata settings
• /queue - Check processing queue

<b>🗑️ Delete Commands:</b>
• /del_caption - Delete caption
• /del_thumb - Delete thumbnail
• /resetmetadata - Reset metadata to default

<b>⚡ Control Commands:</b>
• /metadata - Toggle metadata ON/OFF
• /mediatype - Set media type preference

<b>👑 Admin Commands (Private Chat Only):</b>
• /stats - Bot statistics
• /clearqueue - Clear processing queue
• /restart - Restart bot
• /broadcast - Broadcast message
• /adminpriority - Toggle admin priority mode
• /stop - Stop current admin priority task

<b>📖 Guide:</b>
1. First use /autorename in private chat to set rename format
2. Send any video file in group to auto rename
3. Use /queue to check processing status
4. Customize with /set_caption and /settitle etc.

<b>📝 Variables for Format:</b>
• {filename} - Original filename
• {season} - Season number
• {episode} - Episode number
• {quality} - Video quality
• {filesize} - File size
• {duration} - Duration

<b>Example:</b>
<code>/autorename {filename} [S{season}E{episode}] - {quality}</code>"""

# ==================== ENHANCED QUEUE SYSTEM ====================
class EnhancedQueue:
    """Enhanced queue with sequence maintenance"""
    def __init__(self):
        self.queue = deque()  # Main queue using deque for FIFO
        self.processing_queue = deque()  # Currently processing tasks
        self.waiting_tasks = deque()  # Tasks waiting due to admin priority
        self.admin_tasks = deque()  # Admin priority tasks
        self.completed_tasks = deque(maxlen=100)  # Recent completed tasks
        self.current_task = None
        self.current_task_id = None
        self.is_processing = False
        self.admin_priority = False
        self.active_admin_task = None
        self.lock = asyncio.Lock()
        self.task_counter = 0
        self.message_id_tracker = {}  # Track message IDs for sequence
        
    def generate_task_id(self, user_id, message_id):
        """Generate unique task ID"""
        timestamp = int(time.time())
        return f"{user_id}_{timestamp}_{message_id}"
    
    def add_task(self, task_data):
        """Add task to queue in correct sequence"""
        # Store task data with sequence info
        task_data['sequence_number'] = task_data['message_id']
        task_data['added_time'] = time.time()
        task_data['status'] = 'queued'
        
        # Add to appropriate queue
        if task_data.get('is_admin') and self.admin_priority:
            self.admin_tasks.append(task_data)
            position = len(self.admin_tasks)
            queue_type = 'admin'
        else:
            # Add to main queue sorted by message_id
            self.queue.append(task_data)
            
            # Sort queue by message_id to maintain sequence
            self.queue = deque(sorted(self.queue, key=lambda x: x['message_id']))
            position = len(self.queue)
            queue_type = 'normal'
        
        # Track message ID
        self.message_id_tracker[task_data['message_id']] = task_data['task_id']
        self.task_counter += 1
        
        return task_data['task_id'], position, queue_type
    
    def get_next_task(self):
        """Get next task based on priority"""
        if self.active_admin_task:
            return None  # Admin task is currently active
        
        # Check admin tasks first if admin priority is enabled
        if self.admin_priority and self.admin_tasks:
            task = self.admin_tasks.popleft()
            self.active_admin_task = task
            return task
        
        # Get next task from main queue
        if self.queue:
            task = self.queue.popleft()
            return task
        
        return None
    
    def complete_task(self, task_id):
        """Mark task as completed"""
        for task in list(self.processing_queue):
            if task['task_id'] == task_id:
                self.processing_queue.remove(task)
                task['status'] = 'completed'
                task['completed_time'] = time.time()
                self.completed_tasks.append(task)
                
                # Clear active admin task if this was it
                if self.active_admin_task and self.active_admin_task['task_id'] == task_id:
                    self.active_admin_task = None
                
                return True
        return False
    
    def fail_task(self, task_id, error_message):
        """Mark task as failed"""
        for task in list(self.processing_queue):
            if task['task_id'] == task_id:
                self.processing_queue.remove(task)
                task['status'] = 'failed'
                task['error'] = error_message
                task['failed_time'] = time.time()
                return True
        return False
    
    def pause_current_task(self):
        """Pause current task for admin priority"""
        if self.current_task:
            self.waiting_tasks.append(self.current_task)
            self.current_task = None
            self.current_task_id = None
            return True
        return False
    
    def resume_paused_tasks(self):
        """Resume paused tasks"""
        resumed = 0
        while self.waiting_tasks:
            task = self.waiting_tasks.popleft()
            self.queue.appendleft(task)  # Add to front of queue
            resumed += 1
        return resumed
    
    def clear_queue(self):
        """Clear all queues"""
        self.queue.clear()
        self.admin_tasks.clear()
        self.waiting_tasks.clear()
        self.processing_queue.clear()
        self.current_task = None
        self.current_task_id = None
        self.active_admin_task = None
    
    def get_queue_stats(self):
        """Get queue statistics"""
        return {
            'normal': len(self.queue),
            'admin': len(self.admin_tasks),
            'waiting': len(self.waiting_tasks),
            'processing': len(self.processing_queue),
            'completed': len(self.completed_tasks),
            'current_task': self.current_task_id,
            'admin_priority': self.admin_priority
        }
    
    def get_queue_list(self, limit=10):
        """Get list of tasks in queue"""
        tasks = []
        
        # Add admin tasks first
        for i, task in enumerate(list(self.admin_tasks)[:limit]):
            tasks.append({
                'position': i + 1,
                'task_id': task['task_id'],
                'file_name': task['file_name'][:30],
                'user_id': task['user_id'],
                'is_admin': True,
                'message_id': task['message_id']
            })
        
        # Add normal tasks
        start_idx = len(tasks)
        for i, task in enumerate(list(self.queue)[:limit - len(tasks)]):
            tasks.append({
                'position': start_idx + i + 1,
                'task_id': task['task_id'],
                'file_name': task['file_name'][:30],
                'user_id': task['user_id'],
                'is_admin': False,
                'message_id': task['message_id']
            })
        
        return tasks

# Global queue instance
queue = EnhancedQueue()

# ==================== DATABASE ====================
class Database:
    def __init__(self):
        self.client = motor.motor_asyncio.AsyncIOMotorClient(Config.DB_URL)
        self.db = self.client[Config.DB_NAME]
        self.col = self.db.users
    
    def new_user(self, user_id):
        return {
            "_id": int(user_id),
            "join_date": datetime.now().isoformat(),
            "file_id": None,
            "caption": None,
            "metadata": True,
            "title": "Encoded by @Codeflix_Bots",
            "author": "@Codeflix_Bots",
            "artist": "@Codeflix_Bots",
            "audio": "By @Codeflix_Bots",
            "subtitle": "By @Codeflix_Bots",
            "video": "Encoded By @Codeflix_Bots",
            "format_template": None,
            "media_type": "document",
            "group_thumb": None,
            "last_activity": datetime.now().isoformat()
        }
    
    async def add_user(self, user_id):
        if not await self.is_user_exist(user_id):
            user = self.new_user(user_id)
            await self.col.insert_one(user)
    
    async def is_user_exist(self, user_id):
        user = await self.col.find_one({"_id": int(user_id)})
        return bool(user)
    
    async def total_users_count(self):
        return await self.col.count_documents({})
    
    async def get_all_users(self):
        return self.col.find({})
    
    async def set_thumbnail(self, user_id, file_id):
        await self.col.update_one({"_id": int(user_id)}, {"$set": {"file_id": file_id}})
    
    async def get_thumbnail(self, user_id):
        user = await self.col.find_one({"_id": int(user_id)})
        return user.get("file_id", None) if user else None
    
    async def set_group_thumbnail(self, user_id, file_id):
        await self.col.update_one({"_id": int(user_id)}, {"$set": {"group_thumb": file_id}})
    
    async def get_group_thumbnail(self, user_id):
        user = await self.col.find_one({"_id": int(user_id)})
        return user.get("group_thumb", None) if user else None
    
    async def set_caption(self, user_id, caption):
        await self.col.update_one({"_id": int(user_id)}, {"$set": {"caption": caption}})
    
    async def get_caption(self, user_id):
        user = await self.col.find_one({"_id": int(user_id)})
        return user.get("caption", None) if user else None
    
    async def set_format_template(self, user_id, format_template):
        await self.col.update_one({"_id": int(user_id)}, {"$set": {"format_template": format_template}})
    
    async def get_format_template(self, user_id):
        user = await self.col.find_one({"_id": int(user_id)})
        return user.get("format_template", None) if user else None
    
    async def set_media_preference(self, user_id, media_type):
        await self.col.update_one({"_id": int(user_id)}, {"$set": {"media_type": media_type}})
    
    async def get_media_preference(self, user_id):
        user = await self.col.find_one({"_id": int(user_id)})
        return user.get("media_type", "document") if user else "document"
    
    async def get_metadata(self, user_id):
        user = await self.col.find_one({"_id": int(user_id)})
        return user.get("metadata", True) if user else True
    
    async def set_metadata(self, user_id, metadata):
        await self.col.update_one({"_id": int(user_id)}, {"$set": {"metadata": metadata}})
    
    async def get_title(self, user_id):
        user = await self.col.find_one({"_id": int(user_id)})
        return user.get("title", "Encoded by @Codeflix_Bots") if user else "Encoded by @Codeflix_Bots"
    
    async def set_title(self, user_id, title):
        await self.col.update_one({"_id": int(user_id)}, {"$set": {"title": title}})
    
    async def get_author(self, user_id):
        user = await self.col.find_one({"_id": int(user_id)})
        return user.get("author", "@Codeflix_Bots") if user else "@Codeflix_Bots"
    
    async def set_author(self, user_id, author):
        await self.col.update_one({"_id": int(user_id)}, {"$set": {"author": author}})
    
    async def get_artist(self, user_id):
        user = await self.col.find_one({"_id": int(user_id)})
        return user.get("artist", "@Codeflix_Bots") if user else "@Codeflix_Bots"
    
    async def set_artist(self, user_id, artist):
        await self.col.update_one({"_id": int(user_id)}, {"$set": {"artist": artist}})
    
    async def get_audio(self, user_id):
        user = await self.col.find_one({"_id": int(user_id)})
        return user.get("audio", "By @Codeflix_Bots") if user else "By @Codeflix_Bots"
    
    async def set_audio(self, user_id, audio):
        await self.col.update_one({"_id": int(user_id)}, {"$set": {"audio": audio}})
    
    async def get_subtitle(self, user_id):
        user = await self.col.find_one({"_id": int(user_id)})
        return user.get("subtitle", "By @Codeflix_Bots") if user else "By @Codeflix_Bots"
    
    async def set_subtitle(self, user_id, subtitle):
        await self.col.update_one({"_id": int(user_id)}, {"$set": {"subtitle": subtitle}})
    
    async def get_video(self, user_id):
        user = await self.col.find_one({"_id": int(user_id)})
        return user.get("video", "Encoded By @Codeflix_Bots") if user else "Encoded By @Codeflix_Bots"
    
    async def set_video(self, user_id, video):
        await self.col.update_one({"_id": int(user_id)}, {"$set": {"video": video}})

# Initialize database
db = Database()

# ==================== UTILITY FUNCTIONS ====================
def humanbytes(size):
    """Convert bytes to human readable format"""
    if not size:
        return "0 B"
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if size < 1024.0:
            return f"{size:.2f} {unit}"
        size /= 1024.0
    return f"{size:.2f} PB"

def TimeFormatter(milliseconds: int) -> str:
    seconds, milliseconds = divmod(int(milliseconds), 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    days, hours = divmod(hours, 24)
    tmp = ((str(days) + "ᴅ, ") if days else "") + \
          ((str(hours) + "ʜ, ") if hours else "") + \
          ((str(minutes) + "ᴍ, ") if minutes else "") + \
          ((str(seconds) + "ꜱ, ") if seconds else "")
    return tmp[:-2] or "0 s"

async def progress_for_pyrogram(current, total, ud_type, message, start):
    """Progress handler with flood wait protection"""
    now = time.time()
    diff = now - start
    
    # Update every 5 seconds to avoid flood wait
    if diff % 5 < 0.1 or current == total:
        percentage = current * 100 / total
        speed = current / diff if diff > 0 else 0
        elapsed_time = round(diff) * 1000
        
        if speed > 0:
            time_to_completion = round((total - current) / speed) * 1000
            estimated_total_time = elapsed_time + time_to_completion
        else:
            time_to_completion = 0
            estimated_total_time = elapsed_time

        elapsed_time_str = TimeFormatter(milliseconds=elapsed_time)
        estimated_total_time_str = TimeFormatter(milliseconds=estimated_total_time)

        progress = "{0}{1}".format(
            ''.join(["█" for _ in range(math.floor(percentage / 5))]),
            ''.join(["░" for _ in range(20 - math.floor(percentage / 5))])
        )
        
        if speed > 1024*1024:
            speed_str = f"{speed/(1024*1024):.2f} MB/s"
        elif speed > 1024:
            speed_str = f"{speed/1024:.2f} KB/s"
        else:
            speed_str = f"{speed:.2f} B/s"
        
        tmp = f"""\n
<b>» Size</b> : {humanbytes(current)} | {humanbytes(total)}
<b>» Done</b> : {round(percentage, 2)}%
<b>» Speed</b> : {speed_str}
<b>» ETA</b> : {estimated_total_time_str if estimated_total_time_str else "0 s"} """
        
        try:
            await message.edit(text=f"{ud_type}\n\n{progress}{tmp}")
        except FloodWait as e:
            await asyncio.sleep(e.x)
        except:
            pass

# ==================== DOWNLOAD FUNCTION ====================
async def download_file_safe(client, message, file_path, status_msg, start_time):
    """Safe download with proper error handling"""
    try:
        # Get file size
        file_size = 0
        if message.document:
            file_size = message.document.file_size
        elif message.video:
            file_size = message.video.file_size
        elif message.audio:
            file_size = message.audio.file_size
        
        # Create directory if not exists
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        
        # Download file with progress
        downloaded = 0
        last_update = start_time
        
        # Use simple download method
        file = await client.download_media(
            message,
            file_name=file_path,
            progress=lambda c, t: asyncio.create_task(
                progress_for_pyrogram(c, t, "📥 Downloading...", status_msg, start_time)
            ) if time.time() - last_update >= 5 else None
        )
        
        if file and os.path.exists(file):
            file_size = os.path.getsize(file)
            await status_msg.edit_text(f"✅ **Download Complete!**\nSize: {humanbytes(file_size)}")
            return file, file_size
        
        raise Exception("Download failed")
        
    except FloodWait as e:
        await status_msg.edit_text(f"⏳ Flood wait: {e.x} seconds. Waiting...")
        await asyncio.sleep(e.x)
        # Retry after flood wait
        return await download_file_safe(client, message, file_path, status_msg, start_time)
    except Exception as e:
        await status_msg.edit_text(f"❌ Download error: {str(e)[:100]}")
        raise

# ==================== FILE PROCESSING FUNCTIONS ====================
def extract_season_episode(filename):
    """Extract season and episode numbers from filename"""
    patterns = [
        (r'S(\d+)(?:E|EP)(\d+)', ('season', 'episode')),
        (r'S(\d+)[\s-]*(?:E|EP)(\d+)', ('season', 'episode')),
        (r'Season\s*(\d+)\s*Episode\s*(\d+)', ('season', 'episode')),
        (r'\[S(\d+)\]\[E(\d+)\]', ('season', 'episode')),
        (r'S(\d+)[^\d]*(\d+)', ('season', 'episode')),
        (r'(?:E|EP|Episode)\s*(\d+)', (None, 'episode')),
        (r'\b(\d+)\b', (None, 'episode'))
    ]
    
    for pattern, (season_group, episode_group) in patterns:
        match = re.search(pattern, filename, re.IGNORECASE)
        if match:
            season = match.group(1) if season_group else None
            episode = match.group(2) if episode_group else match.group(1)
            return season, episode
    return None, None

def extract_quality(filename):
    """Extract quality information from filename"""
    quality_patterns = [
        (r'\b(\d{3,4}[pi])\b', lambda m: m.group(1)),
        (r'\b(4k|2160p)\b', lambda m: "4K"),
        (r'\b(2k|1440p)\b', lambda m: "2K"),
        (r'\b(HDRip|HDTV|WEB-DL|WEBRip|BluRay)\b', lambda m: m.group(1)),
        (r'\[(\d{3,4}[pi])\]', lambda m: m.group(1))
    ]
    
    for pattern, extractor in quality_patterns:
        match = re.search(pattern, filename, re.IGNORECASE)
        if match:
            return extractor(match)
    return "Unknown"

async def cleanup_files(*paths):
    """Safely remove files if they exist"""
    for path in paths:
        try:
            if path and os.path.exists(path):
                if os.path.isfile(path):
                    os.remove(path)
                elif os.path.isdir(path):
                    shutil.rmtree(path)
        except Exception as e:
            print(f"Error removing {path}: {e}")

async def process_thumbnail(thumb_path):
    """Process and resize thumbnail image"""
    if not thumb_path or not os.path.exists(thumb_path):
        return None
    
    try:
        with Image.open(thumb_path) as img:
            if img.mode != 'RGB':
                img = img.convert('RGB')
            img.thumbnail((320, 320))
            img.save(thumb_path, "JPEG", quality=85)
        return thumb_path
    except Exception as e:
        print(f"Thumbnail processing error: {e}")
        await cleanup_files(thumb_path)
        return None

async def add_metadata_correct(input_path, output_path, user_id):
    """Add metadata to media file"""
    # Find ffmpeg
    ffmpeg_path = None
    for path in ['ffmpeg', '/usr/bin/ffmpeg', '/usr/local/bin/ffmpeg', '/bin/ffmpeg']:
        if shutil.which(path):
            ffmpeg_path = path
            break
    
    if not ffmpeg_path:
        raise RuntimeError("FFmpeg not found.")
    
    # Get metadata from database
    title = await db.get_title(user_id)
    artist = await db.get_artist(user_id)
    author = await db.get_author(user_id)
    video_title = await db.get_video(user_id)
    audio_title = await db.get_audio(user_id)
    subtitle_title = await db.get_subtitle(user_id)
    
    def escape_metadata(text):
        return text.replace('"', '\\"').replace("'", "\\'")
    
    # Build ffmpeg command
    cmd = [
        ffmpeg_path, '-i', input_path,
        '-map', '0',
        '-c', 'copy',
        '-metadata', f'title={escape_metadata(title)}',
        '-metadata', f'artist={escape_metadata(artist)}',
        '-metadata', f'author={escape_metadata(author)}',
        '-metadata', f'comment={escape_metadata(video_title)}',
        '-y', output_path
    ]
    
    # Run ffmpeg
    process = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE
    )
    
    try:
        stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=300)
        
        if process.returncode != 0:
            error_msg = stderr.decode() if stderr else "Unknown error"
            raise RuntimeError(f"FFmpeg error: {error_msg[:200]}")
    
    except asyncio.TimeoutError:
        if process:
            try:
                process.kill()
            except:
                pass
        raise RuntimeError("FFmpeg processing timeout")
    
    # Verify output
    if not os.path.exists(output_path):
        raise RuntimeError("Output file was not created")
    
    if os.path.getsize(output_path) == 0:
        raise RuntimeError("Output file is empty")
    
    return output_path

# ==================== QUEUE WORKER ====================
async def queue_worker():
    """Main queue processing worker"""
    while True:
        try:
            # Check if we should process tasks
            if queue.is_processing:
                await asyncio.sleep(1)
                continue
            
            # Get next task
            task = queue.get_next_task()
            if not task:
                await asyncio.sleep(2)
                continue
            
            # Start processing
            async with queue.lock:
                queue.is_processing = True
                queue.current_task = task
                queue.current_task_id = task['task_id']
                
                print(f"Processing task: {task['task_id']}")
                
                try:
                    # Process with timeout
                    await asyncio.wait_for(
                        process_task(task),
                        timeout=Config.TIMEOUT_SECONDS
                    )
                    
                    # Mark as completed
                    queue.complete_task(task['task_id'])
                    print(f"Task completed: {task['task_id']}")
                    
                except asyncio.TimeoutError:
                    print(f"Task timeout: {task['task_id']}")
                    queue.fail_task(task['task_id'], "Timeout after 5 minutes")
                    
                    # Notify user
                    try:
                        await app.send_message(
                            task['chat_id'],
                            f"❌ **Task Timeout**\n\n"
                            f"Task ID: `{task['task_id']}`\n"
                            f"File: `{task['file_name'][:50]}`\n"
                            f"Error: Processing timeout after 5 minutes",
                            reply_to_message_id=task['message_id']
                        )
                    except:
                        pass
                        
                except Exception as e:
                    print(f"Task error: {e}")
                    queue.fail_task(task['task_id'], str(e)[:200])
                    
                    # Notify user
                    try:
                        await app.send_message(
                            task['chat_id'],
                            f"❌ **Task Failed**\n\n"
                            f"Task ID: `{task['task_id']}`\n"
                            f"File: `{task['file_name'][:50]}`\n"
                            f"Error: {str(e)[:200]}",
                            reply_to_message_id=task['message_id']
                        )
                    except:
                        pass
                        
                finally:
                    queue.is_processing = False
                    queue.current_task = None
                    queue.current_task_id = None
                    await asyncio.sleep(1)
                    
        except Exception as e:
            print(f"Queue worker error: {e}")
            await asyncio.sleep(5)

async def process_task(task):
    """Process a single task"""
    try:
        # Get the message
        try:
            message = await app.get_messages(
                chat_id=task['chat_id'],
                message_ids=task['message_id']
            )
        except MessageIdInvalid:
            raise Exception("Message not found - may have been deleted")
        
        if not message:
            raise Exception("Message not found")
        
        # Check if user has format template
        format_template = await db.get_format_template(task['user_id'])
        if not format_template:
            raise Exception("No rename format set. Use /autorename in private chat first.")
        
        # Get file info
        if message.document:
            file_name = message.document.file_name or "file"
            file_size = message.document.file_size
            media_type = "document"
            duration = 0
        elif message.video:
            file_name = message.video.file_name or "video.mp4"
            file_size = message.video.file_size
            media_type = "video"
            duration = message.video.duration
        elif message.audio:
            file_name = message.audio.file_name or "audio.mp3"
            file_size = message.audio.file_size
            media_type = "audio"
            duration = message.audio.duration
        else:
            raise Exception("Not a supported file type")
        
        # Extract info for renaming
        base_name = os.path.splitext(file_name)[0]
        ext = os.path.splitext(file_name)[1] or ('.mp4' if media_type == 'video' else '.mp3')
        
        season, episode = extract_season_episode(base_name)
        quality = extract_quality(base_name)
        
        # Create new filename
        new_filename = format_template
        replacements = {
            '{filename}': base_name,
            '{season}': season or '01',
            '{episode}': episode or '01',
            '{quality}': quality,
            '{filesize}': humanbytes(file_size),
            '{duration}': str(timedelta(seconds=duration)) if duration else '00:00:00',
        }
        
        for key, value in replacements.items():
            new_filename = new_filename.replace(key, value)
        
        new_filename = re.sub(r'[<>:"/\\|?*]', '', new_filename)
        new_filename = new_filename.strip() + ext
        
        # Send processing message
        priority_text = "🚨 **ADMIN PRIORITY**\n" if task.get('is_admin') else ""
        status_msg = await app.send_message(
            chat_id=task['chat_id'],
            text=f"{priority_text}🔄 **Processing Started**\n"
                 f"**Task ID:** `{task['task_id']}`\n"
                 f"**File:** `{file_name}`\n"
                 f"**Sequence:** Message ID `{task['message_id']}`\n"
                 f"**New Name:** `{new_filename[:50]}`",
            reply_to_message_id=task['message_id']
        )
        
        download_path = f"downloads/{task['task_id']}{ext}"
        
        try:
            # Download
            start_time = time.time()
            await status_msg.edit_text(f"📥 **Downloading...**\n`{file_name}`")
            
            file_path, downloaded_size = await download_file_safe(
                app, message, download_path, status_msg, start_time
            )
            
            if not file_path:
                raise Exception("Download failed")
            
            # Process metadata if enabled
            output_path = file_path
            metadata_enabled = await db.get_metadata(task['user_id'])
            
            if metadata_enabled:
                try:
                    metadata_path = f"temp/{task['task_id']}_metadata{ext}"
                    await status_msg.edit_text("🔧 **Adding metadata...**")
                    output_path = await add_metadata_correct(file_path, metadata_path, task['user_id'])
                    await cleanup_files(file_path)
                except Exception as e:
                    print(f"Metadata error: {e}")
                    await status_msg.edit_text(f"⚠️ Metadata skipped: {str(e)[:100]}")
            
            # Get thumbnail
            thumb_path = None
            group_thumb = await db.get_group_thumbnail(task['user_id'])
            user_thumb = await db.get_thumbnail(task['user_id'])
            
            if group_thumb:
                try:
                    thumb_path = f"temp/{task['task_id']}_thumb.jpg"
                    await app.download_media(group_thumb, file_name=thumb_path)
                    thumb_path = await process_thumbnail(thumb_path)
                except:
                    thumb_path = None
            
            if not thumb_path and user_thumb:
                try:
                    thumb_path = f"temp/{task['task_id']}_thumb.jpg"
                    await app.download_media(user_thumb, file_name=thumb_path)
                    thumb_path = await process_thumbnail(thumb_path)
                except:
                    thumb_path = None
            
            # Get caption
            caption_template = await db.get_caption(task['user_id']) or "{filename}"
            caption = caption_template.replace("{filename}", os.path.splitext(new_filename)[0])\
                                     .replace("{filesize}", humanbytes(downloaded_size))
            
            # Upload
            await status_msg.edit_text("📤 **Uploading...**")
            upload_start = time.time()
            
            try:
                media_pref = await db.get_media_preference(task['user_id'])
                
                if media_pref == "document" or media_type == "document":
                    await app.send_document(
                        chat_id=task['chat_id'],
                        document=output_path,
                        caption=caption[:1024],
                        thumb=thumb_path,
                        file_name=new_filename,
                        progress=progress_for_pyrogram,
                        progress_args=("📤 Uploading...", status_msg, upload_start),
                        reply_to_message_id=task['message_id']
                    )
                elif media_pref == "video" and media_type == "video":
                    await app.send_video(
                        chat_id=task['chat_id'],
                        video=output_path,
                        caption=caption[:1024],
                        thumb=thumb_path,
                        duration=duration,
                        progress=progress_for_pyrogram,
                        progress_args=("📤 Uploading...", status_msg, upload_start),
                        reply_to_message_id=task['message_id']
                    )
                elif media_pref == "audio" and media_type == "audio":
                    await app.send_audio(
                        chat_id=task['chat_id'],
                        audio=output_path,
                        caption=caption[:1024],
                        thumb=thumb_path,
                        duration=duration,
                        progress=progress_for_pyrogram,
                        progress_args=("📤 Uploading...", status_msg, upload_start),
                        reply_to_message_id=task['message_id']
                    )
                else:
                    await app.send_document(
                        chat_id=task['chat_id'],
                        document=output_path,
                        caption=caption[:1024],
                        thumb=thumb_path,
                        file_name=new_filename,
                        progress=progress_for_pyrogram,
                        progress_args=("📤 Uploading...", status_msg, upload_start),
                        reply_to_message_id=task['message_id']
                    )
                
                # Success message
                await status_msg.delete()
                await app.send_message(
                    chat_id=task['chat_id'],
                    text=f"✅ **File renamed successfully!**\n"
                         f"**New name:** `{new_filename[:50]}`\n"
                         f"**Task ID:** `{task['task_id']}`\n"
                         f"**Sequence:** Message ID `{task['message_id']}`",
                    reply_to_message_id=task['message_id']
                )
                
            except FloodWait as e:
                await status_msg.edit_text(f"⏳ Flood wait: {e.x} seconds. Waiting...")
                await asyncio.sleep(e.x)
                raise
            
        except Exception as e:
            await status_msg.edit_text(f"❌ **Error:** {str(e)[:200]}")
            raise
            
        finally:
            # Cleanup
            await cleanup_files(
                download_path if 'download_path' in locals() else None,
                output_path if 'output_path' in locals() and output_path != download_path else None,
                thumb_path if 'thumb_path' in locals() else None
            )
            
    except Exception as e:
        raise

# ==================== BOT CLIENT ====================
# Create directories
os.makedirs("downloads", exist_ok=True)
os.makedirs("temp", exist_ok=True)

# Initialize bot with proper settings
app = Client(
    "auto_rename_bot",
    api_id=Config.API_ID,
    api_hash=Config.API_HASH,
    bot_token=Config.BOT_TOKEN,
    workers=20,
    sleep_threshold=30,
)

# ==================== GROUP FILE HANDLER ====================
@app.on_message(filters.group)
async def group_file_handler(client, message):
    """Handle files in group"""
    try:
        # Skip bots
        if message.from_user and message.from_user.is_bot:
            return
        
        # Check if it's a video or document
        is_video_file = False
        file_name = ""
        file_size = 0
        
        if message.video:
            is_video_file = True
            file_name = message.video.file_name or "video.mp4"
            file_size = message.video.file_size
        elif message.document:
            # Check mime type for video documents
            mime_type = message.document.mime_type or ""
            if 'video' in mime_type.lower() or '.mkv' in file_name.lower() or '.mp4' in file_name.lower():
                is_video_file = True
                file_name = message.document.file_name or "video"
                file_size = message.document.file_size
        
        if not is_video_file:
            return
        
        # Generate task ID
        task_id = queue.generate_task_id(message.from_user.id, message.id)
        
        # Create task data
        task_data = {
            'task_id': task_id,
            'message_id': message.id,
            'chat_id': message.chat.id,
            'user_id': message.from_user.id,
            'file_name': file_name,
            'file_size': file_size,
            'media_type': 'video',
            'is_admin': message.from_user.id in Config.ADMIN,
            'added_time': time.time()
        }
        
        # Add to queue
        task_id, position, queue_type = queue.add_task(task_data)
        
        # Send notification
        admin_text = "🚨 **ADMIN PRIORITY**\n" if task_data['is_admin'] and queue.admin_priority else ""
        
        await message.reply_text(
            f"{admin_text}✅ **File Added to {queue_type.upper()} Queue**\n\n"
            f"**File:** `{file_name[:50]}`\n"
            f"**Size:** `{humanbytes(file_size)}`\n"
            f"**Task ID:** `{task_id}`\n"
            f"**Sequence:** Message ID `{message.id}`\n"
            f"**Position:** `{position}`\n"
            f"**Queue:** `{queue.get_queue_stats()['normal'] + queue.get_queue_stats()['admin']}` tasks waiting"
        )
        
        print(f"Added task {task_id} to queue. Position: {position}")
        
    except FloodWait as e:
        await asyncio.sleep(e.x)
    except Exception as e:
        print(f"Group handler error: {e}")

# ==================== PRIVATE COMMANDS ====================
@app.on_message(filters.command("start") & filters.private)
async def start_handler(client, message):
    user = message.from_user
    await db.add_user(user.id)
    
    if message.reply_to_message and message.reply_to_message.photo:
        await db.set_thumbnail(user.id, message.reply_to_message.photo.file_id)
        await message.reply_text("✅ Thumbnail saved successfully!")
        return
    
    buttons = InlineKeyboardMarkup([
        [InlineKeyboardButton("📚 ʜᴇʟᴘ", callback_data='help'), 
         InlineKeyboardButton("⚙️ ᴍᴇᴛᴀᴅᴀᴛᴀ", callback_data='metadata')],
        [
            InlineKeyboardButton('📊 Queue Status', callback_data='queue_status'),
            InlineKeyboardButton('👑 Admin', callback_data='admin_panel') 
            if user.id in Config.ADMIN else InlineKeyboardButton(' ', callback_data='none'),
        ]
    ])
    
    if Config.START_PIC:
        await message.reply_photo(
            Config.START_PIC,
            caption=Txt.START_TXT.format(user.mention),
            reply_markup=buttons
        )
    else:
        await message.reply_text(
            Txt.START_TXT.format(user.mention),
            reply_markup=buttons
        )

@app.on_message(filters.command("autorename") & filters.private)
async def autorename_handler(client, message):
    if len(message.command) < 2:
        await message.reply_text(
            "**Please provide a rename format!**\n\n"
            "**Example:** `/autorename {filename} [S{season}E{episode}] - {quality}`\n\n"
            "**Available variables:**\n"
            "- `{filename}`: Original filename\n"
            "- `{season}`: Season number\n"
            "- `{episode}`: Episode number\n"
            "- `{quality}`: Video quality\n"
            "- `{filesize}`: File size\n"
            "- `{duration}`: Duration\n\n"
            "**Note:** Send video files in group to auto rename."
        )
        return
    
    format_template = message.text.split(" ", 1)[1]
    await db.set_format_template(message.from_user.id, format_template)
    
    await message.reply_text(
        f"**✅ Rename format set successfully!**\n\n"
        f"**Your format:** `{format_template}`\n\n"
        "Now send video files in any group (where I'm added) to rename them automatically."
    )

@app.on_message(filters.command("thumbnail") & filters.private)
async def thumbnail_handler(client, message):
    if message.reply_to_message and message.reply_to_message.photo:
        await db.set_thumbnail(message.from_user.id, message.reply_to_message.photo.file_id)
        await message.reply_text("✅ **Thumbnail saved successfully!**")
    else:
        await message.reply_text("**Please reply to a photo with /thumbnail to set it as thumbnail.**")

@app.on_message(filters.command("set_caption") & filters.private)
async def set_caption_handler(client, message):
    if len(message.command) < 2:
        await message.reply_text("**Please provide a caption!**\nExample: `/set_caption Your Caption Here`")
        return
    
    caption = message.text.split(" ", 1)[1]
    await db.set_caption(message.from_user.id, caption)
    await message.reply_text("✅ **Caption saved successfully!**")

@app.on_message(filters.command("settitle") & filters.private)
async def settitle_handler(client, message):
    if len(message.command) < 2:
        await message.reply_text("**Please provide a title!**\nExample: `/settitle Your Title Here`")
        return
    
    title = message.text.split(" ", 1)[1]
    await db.set_title(message.from_user.id, title)
    await message.reply_text("✅ **Title saved successfully!**")

@app.on_message(filters.command("setauthor") & filters.private)
async def setauthor_handler(client, message):
    if len(message.command) < 2:
        await message.reply_text("**Please provide an author!**\nExample: `/setauthor Author Name`")
        return
    
    author = message.text.split(" ", 1)[1]
    await db.set_author(message.from_user.id, author)
    await message.reply_text("✅ **Author saved successfully!**")

@app.on_message(filters.command("setartist") & filters.private)
async def setartist_handler(client, message):
    if len(message.command) < 2:
        await message.reply_text("**Please provide an artist!**\nExample: `/setartist Artist Name`")
        return
    
    artist = message.text.split(" ", 1)[1]
    await db.set_artist(message.from_user.id, artist)
    await message.reply_text("✅ **Artist saved successfully!**")

@app.on_message(filters.command("setaudio") & filters.private)
async def setaudio_handler(client, message):
    if len(message.command) < 2:
        await message.reply_text("**Please provide audio metadata!**\nExample: `/setaudio Audio Info`")
        return
    
    audio = message.text.split(" ", 1)[1]
    await db.set_audio(message.from_user.id, audio)
    await message.reply_text("✅ **Audio metadata saved successfully!**")

@app.on_message(filters.command("setsubtitle") & filters.private)
async def setsubtitle_handler(client, message):
    if len(message.command) < 2:
        await message.reply_text("**Please provide subtitle metadata!**\nExample: `/setsubtitle Subtitle Info`")
        return
    
    subtitle = message.text.split(" ", 1)[1]
    await db.set_subtitle(message.from_user.id, subtitle)
    await message.reply_text("✅ **Subtitle metadata saved successfully!**")

@app.on_message(filters.command("setvideo") & filters.private)
async def setvideo_handler(client, message):
    if len(message.command) < 2:
        await message.reply_text("**Please provide video metadata!**\nExample: `/setvideo Video Info`")
        return
    
    video = message.text.split(" ", 1)[1]
    await db.set_video(message.from_user.id, video)
    await message.reply_text("✅ **Video metadata saved successfully!**")

@app.on_message(filters.command("metadata") & filters.private)
async def metadata_handler(client, message):
    """Toggle metadata on/off"""
    current = await db.get_metadata(message.from_user.id)
    new_status = not current
    await db.set_metadata(message.from_user.id, new_status)
    
    status = "✅ **ENABLED**" if new_status else "❌ **DISABLED**"
    await message.reply_text(f"**Metadata:** {status}")

@app.on_message(filters.command("showmetadata") & filters.private)
async def showmetadata_handler(client, message):
    """Show current metadata settings"""
    metadata = {
        "Title": await db.get_title(message.from_user.id),
        "Author": await db.get_author(message.from_user.id),
        "Artist": await db.get_artist(message.from_user.id),
        "Audio": await db.get_audio(message.from_user.id),
        "Subtitle": await db.get_subtitle(message.from_user.id),
        "Video": await db.get_video(message.from_user.id),
        "Status": "✅ ON" if await db.get_metadata(message.from_user.id) else "❌ OFF"
    }
    
    text = "**📝 Current Metadata Settings:**\n\n"
    for key, value in metadata.items():
        text += f"**{key}:** `{value}`\n"
    
    await message.reply_text(text)

@app.on_message(filters.command("resetmetadata") & filters.private)
async def resetmetadata_handler(client, message):
    """Reset metadata to default"""
    await db.set_title(message.from_user.id, "Encoded by @Codeflix_Bots")
    await db.set_author(message.from_user.id, "@Codeflix_Bots")
    await db.set_artist(message.from_user.id, "@Codeflix_Bots")
    await db.set_audio(message.from_user.id, "By @Codeflix_Bots")
    await db.set_subtitle(message.from_user.id, "By @Codeflix_Bots")
    await db.set_video(message.from_user.id, "Encoded By @Codeflix_Bots")
    await message.reply_text("✅ **Metadata reset to default!**")

@app.on_message(filters.command("queue") & filters.private)
async def queue_command_handler(client, message):
    """Show queue status"""
    stats = queue.get_queue_stats()
    tasks = queue.get_queue_list(limit=10)
    
    text = "**📊 Queue Status**\n\n"
    
    if queue.current_task:
        text += f"**🔄 Currently Processing:**\n"
        text += f"• Task ID: `{queue.current_task_id}`\n"
        text += f"• File: `{queue.current_task['file_name'][:30]}`\n"
        text += f"• User: `{'👑 Admin' if queue.current_task.get('is_admin') else '👤 User'}`\n\n"
    
    text += f"**📥 Queue Statistics:**\n"
    text += f"• Normal Queue: `{stats['normal']}`\n"
    text += f"• Admin Queue: `{stats['admin']}`\n"
    text += f"• Waiting Tasks: `{stats['waiting']}`\n"
    text += f"• Admin Priority: `{'✅ ON' if stats['admin_priority'] else '❌ OFF'}`\n\n"
    
    if tasks:
        text += "**📋 Next in Queue:**\n"
        for task in tasks:
            admin_icon = "👑" if task['is_admin'] else "👤"
            text += f"`{task['position']}.` {admin_icon} `{task['file_name']}` (ID: `{task['message_id']}`)\n"
    else:
        text += "**📭 Queue is empty!**\n"
    
    buttons = InlineKeyboardMarkup([
        [InlineKeyboardButton("🔄 Refresh", callback_data="refresh_queue")],
        [InlineKeyboardButton("🗑️ Clear Queue", callback_data="clear_queue")] 
        if message.from_user.id in Config.ADMIN else InlineKeyboardButton(" ", callback_data="none")
    ])
    
    await message.reply_text(text, reply_markup=buttons)

# ==================== ADMIN COMMANDS ====================
@app.on_message(filters.command("adminpriority") & filters.private & filters.user(Config.ADMIN))
async def adminpriority_handler(client, message):
    """Toggle admin priority"""
    queue.admin_priority = not queue.admin_priority
    status = "✅ **ENABLED**" if queue.admin_priority else "❌ **DISABLED**"
    
    await message.reply_text(
        f"**Admin Priority:** {status}\n\n"
        f"When enabled, admin tasks will be processed before normal tasks."
    )

@app.on_message(filters.command("stop") & filters.private & filters.user(Config.ADMIN))
async def stop_admin_handler(client, message):
    """Stop current admin task"""
    if queue.active_admin_task:
        queue.active_admin_task = None
        await message.reply_text("✅ **Admin priority task stopped.**")
    else:
        await message.reply_text("❌ **No admin task is currently active.**")

@app.on_message(filters.command("clearqueue") & filters.private & filters.user(Config.ADMIN))
async def clearqueue_handler(client, message):
    """Clear all queues"""
    queue.clear_queue()
    await message.reply_text("✅ **All queues cleared successfully!**")

@app.on_message(filters.command("stats") & filters.private & filters.user(Config.ADMIN))
async def stats_handler(client, message):
    """Show bot statistics"""
    total_users = await db.total_users_count()
    uptime = time.strftime("%Hh%Mm%Ss", time.gmtime(time.time() - Config.BOT_UPTIME))
    stats = queue.get_queue_stats()
    
    text = f"**📊 Bot Statistics**\n\n"
    text += f"**• Total Users:** `{total_users}`\n"
    text += f"**• Uptime:** `{uptime}`\n"
    text += f"**• Normal Queue:** `{stats['normal']}`\n"
    text += f"**• Admin Queue:** `{stats['admin']}`\n"
    text += f"**• Processing:** `{'Yes' if queue.is_processing else 'No'}`\n"
    text += f"**• Admin Priority:** `{'ON' if stats['admin_priority'] else 'OFF'}`\n"
    text += f"**• Current Task:** `{queue.current_task_id or 'None'}`\n"
    text += f"**• Active Admin Task:** `{'Yes' if queue.active_admin_task else 'No'}`"
    
    await message.reply_text(text)

@app.on_message(filters.command("restart") & filters.private & filters.user(Config.ADMIN))
async def restart_handler(client, message):
    """Restart bot"""
    await message.reply_text("**🔄 Restarting bot...**")
    os.execl(sys.executable, sys.executable, *sys.argv)

# ==================== CALLBACK QUERY HANDLER ====================
@app.on_callback_query()
async def callback_handler(client, query):
    data = query.data
    user_id = query.from_user.id
    
    try:
        if data == "help":
            buttons = InlineKeyboardMarkup([
                [InlineKeyboardButton("🏠 Home", callback_data='home')],
                [InlineKeyboardButton("⚙️ Metadata", callback_data='metadata')],
                [InlineKeyboardButton("📊 Queue", callback_data='queue_status')]
            ])
            
            await query.message.edit_text(
                Txt.HELP_TXT,
                reply_markup=buttons,
                disable_web_page_preview=True
            )
            await query.answer()
        
        elif data == "home":
            buttons = InlineKeyboardMarkup([
                [InlineKeyboardButton("📚 ʜᴇʟᴘ", callback_data='help'), 
                 InlineKeyboardButton("⚙️ ᴍᴇᴛᴀᴅᴀᴛᴀ", callback_data='metadata')],
                [
                    InlineKeyboardButton('📊 Queue Status', callback_data='queue_status'),
                    InlineKeyboardButton('👑 Admin', callback_data='admin_panel') 
                    if user_id in Config.ADMIN else InlineKeyboardButton(' ', callback_data='none'),
                ]
            ])
            
            await query.message.edit_text(
                Txt.START_TXT.format(query.from_user.mention),
                reply_markup=buttons,
                disable_web_page_preview=True
            )
            await query.answer()
        
        elif data == "metadata":
            metadata_status = await db.get_metadata(user_id)
            status_text = "ON ✅" if metadata_status else "OFF ❌"
            
            buttons = InlineKeyboardMarkup([
                [
                    InlineKeyboardButton("✅ Turn ON", callback_data="metadata_on"),
                    InlineKeyboardButton("❌ Turn OFF", callback_data="metadata_off")
                ],
                [InlineKeyboardButton("📊 View Settings", callback_data="view_metadata")],
                [InlineKeyboardButton("🏠 Home", callback_data="home")]
            ])
            
            await query.message.edit_text(
                f"**Metadata Status:** {status_text}\n\n"
                "Use buttons below to toggle metadata.",
                reply_markup=buttons
            )
            await query.answer()
        
        elif data == "metadata_on":
            await db.set_metadata(user_id, True)
            try:
                await query.answer("Metadata turned ON ✅")
            except QueryIdInvalid:
                pass
            await callback_handler(client, query)
        
        elif data == "metadata_off":
            await db.set_metadata(user_id, False)
            try:
                await query.answer("Metadata turned OFF ❌")
            except QueryIdInvalid:
                pass
            await callback_handler(client, query)
        
        elif data == "view_metadata":
            metadata = {
                "Title": await db.get_title(user_id),
                "Author": await db.get_author(user_id),
                "Artist": await db.get_artist(user_id),
                "Audio": await db.get_audio(user_id),
                "Subtitle": await db.get_subtitle(user_id),
                "Video": await db.get_video(user_id),
                "Status": "ON ✅" if await db.get_metadata(user_id) else "OFF ❌"
            }
            
            text = "**📝 Current Metadata Settings:**\n\n"
            for key, value in metadata.items():
                text += f"**{key}:** `{value}`\n"
            
            buttons = InlineKeyboardMarkup([
                [InlineKeyboardButton("⚙️ Toggle Metadata", callback_data="metadata")],
                [InlineKeyboardButton("🔄 Reset to Default", callback_data="reset_metadata")],
                [InlineKeyboardButton("🏠 Home", callback_data="home")]
            ])
            
            await query.message.edit_text(text, reply_markup=buttons)
            await query.answer()
        
        elif data == "reset_metadata":
            await db.set_title(user_id, "Encoded by @Codeflix_Bots")
            await db.set_author(user_id, "@Codeflix_Bots")
            await db.set_artist(user_id, "@Codeflix_Bots")
            await db.set_audio(user_id, "By @Codeflix_Bots")
            await db.set_subtitle(user_id, "By @Codeflix_Bots")
            await db.set_video(user_id, "Encoded By @Codeflix_Bots")
            try:
                await query.answer("Metadata reset to default!")
            except QueryIdInvalid:
                pass
            await callback_handler(client, query)
        
        elif data == "queue_status":
            await queue_command_handler(client, query.message)
            try:
                await query.answer("Queue status refreshed!")
            except QueryIdInvalid:
                pass
        
        elif data == "refresh_queue":
            await queue_command_handler(client, query.message)
            try:
                await query.answer("Queue refreshed!")
            except QueryIdInvalid:
                pass
        
        elif data == "clear_queue":
            if user_id in Config.ADMIN:
                queue.clear_queue()
                try:
                    await query.answer("Queue cleared!")
                except QueryIdInvalid:
                    pass
                await query.message.edit_text("✅ **Queue cleared successfully!**")
            else:
                try:
                    await query.answer("❌ Admin only!", show_alert=True)
                except QueryIdInvalid:
                    pass
        
        elif data == "admin_panel":
            if user_id in Config.ADMIN:
                buttons = InlineKeyboardMarkup([
                    [
                        InlineKeyboardButton("📊 Stats", callback_data="admin_stats"),
                        InlineKeyboardButton("🔄 Priority", callback_data="toggle_priority")
                    ],
                    [
                        InlineKeyboardButton("🗑️ Clear Queue", callback_data="clear_queue"),
                        InlineKeyboardButton("🛑 Stop Admin", callback_data="stop_admin")
                    ],
                    [InlineKeyboardButton("🏠 Home", callback_data="home")]
                ])
                
                await query.message.edit_text(
                    "**👑 Admin Panel**\n\n"
                    "**Admin Priority:** " + ("✅ Active" if queue.admin_priority else "❌ Inactive") + "\n"
                    "**Queue Size:** " + str(queue.get_queue_stats()['normal'] + queue.get_queue_stats()['admin']) + "\n"
                    "**Processing:** " + ("✅ Yes" if queue.is_processing else "❌ No"),
                    reply_markup=buttons
                )
                await query.answer()
            else:
                try:
                    await query.answer("❌ Admin only!", show_alert=True)
                except QueryIdInvalid:
                    pass
        
        elif data == "admin_stats":
            await stats_handler(client, query.message)
            await query.answer()
        
        elif data == "toggle_priority":
            if user_id in Config.ADMIN:
                queue.admin_priority = not queue.admin_priority
                status = "✅ **ENABLED**" if queue.admin_priority else "❌ **DISABLED**"
                try:
                    await query.answer(f"Admin priority {status}")
                except QueryIdInvalid:
                    pass
                await callback_handler(client, query)
            else:
                try:
                    await query.answer("❌ Admin only!", show_alert=True)
                except QueryIdInvalid:
                    pass
        
        elif data == "stop_admin":
            if user_id in Config.ADMIN:
                if queue.active_admin_task:
                    queue.active_admin_task = None
                    try:
                        await query.answer("Admin task stopped!")
                    except QueryIdInvalid:
                        pass
                else:
                    try:
                        await query.answer("No admin task running!")
                    except QueryIdInvalid:
                        pass
                await callback_handler(client, query)
            else:
                try:
                    await query.answer("❌ Admin only!", show_alert=True)
                except QueryIdInvalid:
                    pass
        
        elif data == "close":
            await query.message.delete()
            await query.answer()
        
        else:
            try:
                await query.answer("Button not implemented!", show_alert=True)
            except QueryIdInvalid:
                pass
    
    except QueryIdInvalid:
        pass  # Ignore invalid query errors
    except Exception as e:
        print(f"Callback error: {e}")
        try:
            await query.answer("Error processing request!", show_alert=True)
        except QueryIdInvalid:
            pass

# ==================== MAIN ====================
async def main():
    """Main function to start the bot"""
    # Start the bot
    await app.start()
    
    # Start queue worker
    asyncio.create_task(queue_worker())
    
    # Get bot info
    me = await app.get_me()
    print(f"✅ Bot started as @{me.username}")
    print(f"✅ Bot ID: {me.id}")
    print("✅ Queue System Active")
    print("✅ Sequence maintained by Message ID")
    print("✅ Admin Priority System Ready")
    print("✅ Flood Wait Handling Enabled")
    
    # Send startup message
    try:
        await app.send_message(
            Config.LOG_CHANNEL,
            f"🤖 **Bot Started Successfully!**\n\n"
            f"**Name:** {me.first_name}\n"
            f"**Username:** @{me.username}\n"
            f"**ID:** `{me.id}`\n"
            f"**Time:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
            f"**Features:** Auto Rename, Metadata, Queue System"
        )
    except:
        pass
    
    # Keep running
    await idle()
    
    # Stop
    await app.stop()

if __name__ == "__main__":
    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Check ffmpeg
    try:
        result = subprocess.run(['ffmpeg', '-version'], capture_output=True, text=True, check=True)
        print("✅ FFmpeg is installed")
    except:
        print("⚠️ FFmpeg not found! Metadata features may not work.")
    
    print("\n" + "="*70)
    print("🚀 Starting Auto Rename Bot with Fixed Metadata & Queue")
    print("="*70)
    print(f"🤖 Bot: {Config.BOT_TOKEN.split(':')[0]}")
    print(f"👑 Admins: {Config.ADMIN}")
    print("📋 Queue System: Enhanced with sequence maintenance")
    print("🔢 Sequence: Maintained by Message ID")
    print("👑 Admin: Priority system enabled")
    print("⏱️ Timeout: 5 minutes per task")
    print("🛡️ Flood Wait: Handled automatically")
    print("="*70 + "\n")
    
    try:
        app.run(main())
    except KeyboardInterrupt:
        print("\n👋 Bot stopped by user")
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()