"""
##########################################
#           TikTok Downloader            #
#           Python Version              #
#           Converted from C#           #
##########################################
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog, scrolledtext
import requests
import json
import re
import os
import sys
import threading
import asyncio
import time
from pathlib import Path
from datetime import datetime
from urllib.parse import urlparse
import shutil
from typing import Optional, List, Dict, Any
import logging
from dataclasses import dataclass, field
import hashlib

# Try to import playwright for browser automation
try:
    from playwright.async_api import async_playwright, Browser, BrowserContext, Page
    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PLAYWRIGHT_AVAILABLE = False
    print("Warning: Playwright not installed. Browser automation features will be disabled.")

# Constants
TIKTOK_API_URL = "https://api22-normal-c-alisg.tiktokv.com/aweme/v1/feed/"
TIKWM_API_URL = "https://www.tikwm.com/api/"
TIKWM_HD_SUBMIT_URL = "https://www.tikwm.com/api/video/task/submit"
DEFAULT_DOWNLOAD_FOLDER = Path.home() / "Desktop" / "TikTokDownloads"
SETTINGS_FILE = Path.home() / "Documents" / "Jettcodey" / "TikTok Downloader" / "appsettings.json"


@dataclass
class AppSettings:
    """Application settings data class"""
    last_download_folder: str = str(DEFAULT_DOWNLOAD_FOLDER)
    last_browsing_path: str = str(Path.home())
    last_download_option: str = "Single Video/Image Download"
    enable_download_logs: bool = True
    enable_json_logs: bool = False
    custom_browser_path: str = ""
    first_run: bool = False
    groq_api_key: str = ""
    enable_groq_captions: bool = False
    preferred_language: str = "auto"  # auto, en, fr, es, de, pt, it, ar, ja, ko, zh
    
    def to_dict(self) -> dict:
        return {
            "last_download_folder": self.last_download_folder,
            "last_browsing_path": self.last_browsing_path,
            "last_download_option": self.last_download_option,
            "enable_download_logs": self.enable_download_logs,
            "enable_json_logs": self.enable_json_logs,
            "custom_browser_path": self.custom_browser_path,
            "first_run": self.first_run,
            "groq_api_key": self.groq_api_key,
            "enable_groq_captions": self.enable_groq_captions,
            "preferred_language": self.preferred_language
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> 'AppSettings':
        return cls(**data)


class SettingsManager:
    """Manages application settings"""
    
    def __init__(self, settings_file: Path = SETTINGS_FILE):
        self.settings_file = settings_file
        self.settings = AppSettings()
        self.load_settings()
    
    def load_settings(self):
        """Load settings from file"""
        try:
            if self.settings_file.exists():
                with open(self.settings_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.settings = AppSettings.from_dict(data)
        except Exception as e:
            print(f"Error loading settings: {e}")
            self.settings = AppSettings()
    
    def save_settings(self):
        """Save settings to file"""
        try:
            self.settings_file.parent.mkdir(parents=True, exist_ok=True)
            with open(self.settings_file, 'w', encoding='utf-8') as f:
                json.dump(self.settings.to_dict(), f, indent=2)
        except Exception as e:
            print(f"Error saving settings: {e}")


class LogManager:
    """Manages logging functionality"""
    
    def __init__(self, enable_logs: bool = True, enable_json_logs: bool = False):
        self.enable_logs = enable_logs
        self.enable_json_logs = enable_json_logs
        self.log_folder = None
        self.log_file = None
        self.json_log_file = None
        self._initialized = False
        self._lock = threading.Lock()
    
    def initialize_logging(self):
        """Initialize logging folders and files"""
        if self._initialized or (not self.enable_logs and not self.enable_json_logs):
            return
        
        try:
            log_folder_name = f"TTDownloader-Logs[{datetime.now().strftime('%Y-%m-%d_%H-%M')}]"
            self.log_folder = Path.home() / "Desktop" / log_folder_name
            self.log_folder.mkdir(parents=True, exist_ok=True)
            
            timestamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
            self.log_file = self.log_folder / f"TikTokDownloaderLog_{timestamp}.txt"
            self.json_log_file = self.log_folder / f"JSON_Log_{timestamp}.json"
            
            self._initialized = True
            self.log_system_info()
        except Exception as e:
            print(f"Error initializing logging: {e}")
    
    def log_system_info(self):
        """Log system information"""
        try:
            import platform
            system_info = f"""
System Information:
OS: {platform.system()} {platform.release()}
Processor: {platform.processor()}
Python Version: {platform.python_version()}
Architecture: {platform.machine()}
"""
            self.log_message(system_info)
        except Exception as e:
            print(f"Error logging system info: {e}")
    
    def log_message(self, message: str):
        """Log a message to the log file"""
        if not self.enable_logs or not self.log_file:
            return
        
        try:
            with self._lock:
                # Redact username from message
                redacted_message = message.replace(os.getlogin(), "[RedactedUsername]")
                with open(self.log_file, 'a', encoding='utf-8') as f:
                    f.write(f"{datetime.now()}: {redacted_message}\n")
        except Exception as e:
            print(f"Error logging message: {e}")
    
    def log_json(self, filename: str, json_content: str):
        """Log JSON response to JSON log file"""
        if not self.enable_json_logs or not self.json_log_file:
            return
        
        try:
            with self._lock:
                with open(self.json_log_file, 'a', encoding='utf-8') as f:
                    f.write(f"[{datetime.now()}] File: {filename}\n")
                    f.write(json_content)
                    f.write("\n\n")
        except Exception as e:
            print(f"Error logging JSON: {e}")
    
    def log_error(self, error_message: str):
        """Log an error message"""
        self.log_message(f"Error: {error_message}")
    
    def log_download(self, filename: str, url: str):
        """Log a download event"""
        if self.enable_logs:
            self.log_message(f"Downloaded file: {filename}, from URL: {url}")


class LanguageDetector:
    """Simple language detector based on bio content, with fallback to URL/username patterns"""
    
    # Language patterns based on common username patterns and TLDs (fallback)
    LANGUAGE_PATTERNS = {
        'fr': ['fr', 'french', 'français', 'france', 'quebec', 'montreal', 'paris', 'lyon', 'marseille'],
        'es': ['es', 'spanish', 'español', 'spain', 'españa', 'madrid', 'barcelona', 'mexico', 'argentina', 'colombia'],
        'de': ['de', 'german', 'deutsch', 'germany', 'deutschland', 'berlin', 'munich', 'hamburg', 'austria', 'swiss'],
        'pt': ['pt', 'portuguese', 'português', 'portugal', 'brazil', 'brasil', 'lisbon', 'rio', 'são paulo'],
        'it': ['it', 'italian', 'italiano', 'italy', 'italia', 'rome', 'milan', 'naples', 'turin'],
        'ar': ['ar', 'arabic', 'العربية', 'saudi', 'uae', 'dubai', 'egypt', 'morocco', 'algeria', 'tunisia'],
        'ja': ['ja', 'japanese', '日本語', 'japan', 'tokyo', 'osaka', 'kyoto'],
        'ko': ['ko', 'korean', '한국어', 'korea', 'seoul', 'busan'],
        'zh': ['zh', 'chinese', '中文', 'china', 'beijing', 'shanghai', 'taiwan', 'hong kong'],
    }
    
    # TLD to language mapping (fallback)
    TLD_LANGUAGES = {
        '.fr': 'fr', '.be': 'fr', '.ch': 'fr', '.ca': 'fr',  # French-speaking regions
        '.es': 'es', '.mx': 'es', '.ar': 'es', '.co': 'es', '.pe': 'es', '.ve': 'es',  # Spanish-speaking
        '.de': 'de', '.at': 'de', '.ch': 'de',  # German-speaking
        '.pt': 'pt', '.br': 'pt',  # Portuguese-speaking
        '.it': 'it',  # Italian
        '.sa': 'ar', '.ae': 'ar', '.eg': 'ar', '.ma': 'ar', '.dz': 'ar', '.tn': 'ar',  # Arabic-speaking
        '.jp': 'ja',  # Japanese
        '.kr': 'ja',  # Korean
        '.cn': 'zh', '.tw': 'zh', '.hk': 'zh',  # Chinese-speaking
    }
    
    @classmethod
    def detect_from_bio(cls, bio_text: str) -> str:
        """Detect language from bio text content (primary method)"""
        if not bio_text or not bio_text.strip():
            return 'en'  # Default to English if no bio
        
        bio_lower = bio_text.lower()
        
        # Language detection patterns based on common words/phrases
        language_indicators = {
            'fr': [
                # French common words
                'bonjour', 'salut', 'merci', 's\'il vous plaît', 'please', 'oui', 'non', 'd\'accord',
                'français', 'france', 'paris', 'lyon', 'marseille', 'lille', 'nice', 'nantes',
                'toulouse', 'strasbourg', 'bordeaux', 'montpellier', 'rennes', 'reims',
                'amour', 'coeur', 'vie', 'rêve', 'espoir', 'bonheur', 'joie', 'tristesse',
                'ami', 'amie', 'famille', 'maison', 'travail', 'école', 'université',
                'été', 'hiver', 'printemps', 'automne', 'saison', 'moment', 'temps',
                'toujours', 'jamais', 'souvent', 'parfois', 'encore', 'déjà', 'maintenant',
                'alors', 'ensuite', 'après', 'avant', 'pendant', 'sans', 'avec', 'pour',
                'le', 'la', 'les', 'un', 'une', 'des', 'du', 'de la', 'au', 'aux',
                # French special characters and patterns
                'é', 'è', 'ê', 'ë', 'à', 'ù', 'î', 'ô', 'ç', 'œ', 'æ'
            ],
            'es': [
                # Spanish common words
                'hola', 'gracias', 'por favor', 'de nada', 'sí', 'no', 'buenos días', 'buenas noches',
                'español', 'españa', 'madrid', 'barcelona', 'mexico', 'argentina', 'colombia',
                'amor', 'corazón', 'vida', 'sueño', 'esperanza', 'felicidad', 'alegría', 'tristeza',
                'amigo', 'amiga', 'familia', 'casa', 'trabajo', 'escuela', 'universidad',
                'verano', 'invierno', 'primavera', 'otoño', 'momento', 'tiempo',
                'siempre', 'nunca', 'a menudo', 'a veces', 'todavía', 'ahora',
                'entonces', 'después', 'antes', 'durante', 'sin', 'con', 'para',
                # Spanish special characters
                'ñ', 'á', 'é', 'í', 'ó', 'ú', 'ü', '¿', '¡'
            ],
            'de': [
                # German common words
                'hallo', 'danke', 'bitte', 'nein', 'ja', 'nein', 'guten tag', 'gute nacht',
                'deutsch', 'deutschland', 'berlin', 'münchen', 'hamburg', 'köln', 'frankfurt',
                'liebe', 'herz', 'leben', 'traum', 'hoffnung', 'glück', 'freude', 'trauer',
                'freund', 'freundin', 'familie', 'haus', 'arbeit', 'schule', 'universität',
                'sommer', 'winter', 'frühling', 'herbst', 'moment', 'zeit',
                'immer', 'nie', 'oft', 'manchmal', 'jetzt', 'jetzt',
                'dann', 'nachher', 'vorher', 'während', 'ohne', 'mit', 'für',
                # German special characters
                'ä', 'ö', 'ü', 'ß', 'ö', 'ä', 'ü'
            ],
            'pt': [
                # Portuguese common words
                'olá', 'obrigado', 'por favor', 'de nada', 'sim', 'não', 'bom dia', 'boa noite',
                'português', 'portugal', 'brasil', 'lisboa', 'rio', 'são paulo',
                'amor', 'coração', 'vida', 'sonho', 'esperança', 'felicidade', 'alegria', 'tristeza',
                'amigo', 'amiga', 'família', 'casa', 'trabalho', 'escola', 'universidade',
                'verão', 'inverno', 'primavera', 'outono', 'momento', 'tempo',
                'sempre', 'nunca', 'frequentemente', 'às vezes', 'ainda', 'agora',
                'então', 'depois', 'antes', 'durante', 'sem', 'com', 'para',
                # Portuguese special characters
                'ã', 'õ', 'á', 'é', 'í', 'ó', 'ú', 'ç', 'ê'
            ],
            'it': [
                # Italian common words
                'ciao', 'grazie', 'prego', 'di niente', 'sì', 'no', 'buongiorno', 'buona sera',
                'italiano', 'italia', 'roma', 'milano', 'napoli', 'torino', 'venezia',
                'amore', 'cuore', 'vita', 'sogno', 'speranza', 'felicità', 'gioia', 'tristezza',
                'amico', 'amica', 'famiglia', 'casa', 'lavoro', 'scuola', 'università',
                'estate', 'inverno', 'primavera', 'autunno', 'momento', 'tempo',
                'sempre', 'mai', 'spesso', 'a volte', 'ancora', 'ora',
                'allora', 'dopo', 'prima', 'durante', 'senza', 'con', 'per',
                # Italian special characters
                'à', 'è', 'é', 'ì', 'ò', 'ù'
            ],
            'ar': [
                # Arabic common words
                'مرحبا', 'شكرا', 'من فضلك', 'عفوا', 'نعم', 'لا', 'صباح الخير', 'مساء الخير',
                # Arabic script detection (if any Arabic characters present)
                'ا', 'ب', 'ت', 'ث', 'ج', 'ح', 'خ', 'د', 'ذ', 'ر', 'ز', 'س', 'ش', 'ص', 'ض', 'ط', 'ظ', 'ع', 'غ', 'ف', 'ق', 'ك', 'ل', 'م', 'ن', 'ه', 'و', 'ي'
            ],
            'ja': [
                # Japanese common words
                'こんにちは', 'ありがとう', 'お願いします', 'いいえ', 'いいえ', 'おはよう', 'おやすみ',
                '日本語', '日本', '東京', '大阪', '京都',
                # Japanese script detection
                'あ', 'い', 'う', 'え', 'お', 'か', 'き', 'く', 'け', 'こ', 'さ', 'し', 'す', 'せ', 'そ', 'た', 'ち', 'つ', 'て', 'で', 'ど', 'な', 'に', 'ぬ', 'ね', 'の', 'は', 'ば', 'ぱ', 'ま', 'み', 'む', 'め', 'も', 'や', 'ゆ', 'よ', 'ら', 'り', 'る', 'れ', 'ろ', 'わ', 'を', 'ん'
            ],
            'ko': [
                # Korean common words
                '안녕하세요', '감사합니다', '제발', '네', '아니요', '좋은 아침', '안녕히 주무세요',
                '한국어', '한국', '서울', '부산',
                # Korean script detection
                '가', '나', '다', '라', '마', '바', '사', '아', '자', '차', '카', '타', '파', '하'
            ],
            'zh': [
                # Chinese common words
                '你好', '谢谢', '请', '是的', '不', '早上好', '晚安',
                '中文', '中国', '北京', '上海', '台湾', '香港',
                # Chinese script detection
                '的', '了', '是', '我', '你', '他', '她', '它', '我们', '你们', '他们', '这', '那', '有', '没', '在', '去', '来'
            ]
        }
        
        # Count matches for each language
        language_scores = {lang: 0 for lang in language_indicators.keys()}
        
        for lang, indicators in language_indicators.items():
            for indicator in indicators:
                if indicator in bio_lower:
                    language_scores[lang] += 1
        
        # Find language with highest score
        max_score = max(language_scores.values())
        if max_score > 0:
            # Get all languages with max score
            top_languages = [lang for lang, score in language_scores.items() if score == max_score]
            return top_languages[0] if top_languages else 'en'
        
        # Special character detection for scripts
        if any(char in bio_lower for char in ['ا', 'ب', 'ت', 'ث', 'ج', 'ح', 'خ', 'د', 'ذ', 'ر', 'ز', 'س', 'ش', 'ص', 'ض', 'ط', 'ظ', 'ع', 'غ', 'ف', 'ق', 'ك', 'ل', 'م', 'ن', 'ه', 'و', 'ي']):
            return 'ar'
        if any(char in bio_lower for char in ['あ', 'い', 'う', 'え', 'お', 'か', 'き', 'く', 'け', 'こ', 'さ', 'し', 'す', 'せ', 'そ', 'た', 'ち', 'つ', 'て', 'で', 'ど', 'な', 'に', 'ぬ', 'ね', 'の', 'は', 'ば', 'ぱ', 'ま', 'み', 'む', 'め', 'も', 'や', 'ゆ', 'よ', 'ら', 'り', 'る', 'れ', 'ろ', 'わ', 'を', 'ん']):
            return 'ja'
        if any(char in bio_lower for char in ['가', '나', '다', '라', '마', '바', '사', '아', '자', '차', '카', '타', '파', '하']):
            return 'ko'
        if any(char in bio_lower for char in ['的', '了', '是', '我', '你', '他', '她', '它', '我们', '你们', '他们', '这', '那', '有', '没', '在', '去', '来']):
            return 'zh'
        
        return 'en'  # Default to English
    
    @classmethod
    def detect_from_url(cls, url: str) -> str:
        """Detect language from URL patterns (fallback method)"""
        url_lower = url.lower()
        
        # Check TLD in URL
        for tld, lang in cls.TLD_LANGUAGES.items():
            if tld in url_lower:
                return lang
        
        # Extract username and detect from it
        if '@' in url_lower:
            username = url_lower.split('@')[1].split('/')[0]
            return cls.detect_from_username(username)
        
        return 'en'  # Default to English
    
    @classmethod
    def detect_from_username(cls, username: str) -> str:
        """Detect language from username patterns (fallback method)"""
        username_lower = username.lower()
        
        # Check TLD patterns in username
        for tld, lang in cls.TLD_LANGUAGES.items():
            if tld in username_lower:
                return lang
        
        # Check language patterns
        for lang, patterns in cls.LANGUAGE_PATTERNS.items():
            for pattern in patterns:
                if pattern in username_lower:
                    return lang
        
        return 'en'  # Default to English


class GroqCaptionGenerator:
    """Generates captions using Groq API with token optimization and multi-language support"""
    
    def __init__(self, api_key: str = ""):
        self.api_key = api_key
        self.base_url = "https://api.groq.com/openai/v1/chat/completions"
        self.caption_cache = {}  # Cache for generated captions to avoid duplicate API calls
        
        # Multi-language caption templates (no API call needed)
        self.caption_templates = {
            'en': [
                "POV: You're living your best life ✨",
                "This hit different when you're alone 💫",
                "Tell me I'm not the only one who does this 😂",
                "When you finally find the perfect outfit 👗",
                "Main character energy activated 🌟",
                "No thoughts, just vibes 💭",
                "Can't relate to this at all 🙃",
                "My daily routine in a nutshell 📅",
                "If you know you know 😉",
                "Living for this moment 💖"
            ],
            'fr': [
                "Quand on vit sa meilleure vie ✨",
                "Ça touche autrement quand on est seul 💫",
                "Dites-moi que je suis pas le seul à faire ça 😂",
                "Quand on trouve enfin la tenue parfaite 👗",
                "Énergie de personnage principal activée 🌟",
                "Aucune pensée, juste des vibes 💭",
                "Je peux pas du tout m'identifier à ça 🙃",
                "Ma routine quotidienne en résumé 📅",
                "Si tu sais tu sais 😉",
                "Vivre pour ce moment 💖"
            ],
            'es': [
                "PDV: Estás viviendo tu mejor vida ✨",
                "Esto golpea diferente cuando estás solo 💫",
                "Dime que no soy el único que hace esto 😂",
                "Cuando finalmente encuentras el outfit perfecto 👗",
                "Energía de protagonista activada 🌟",
                "Sin pensamientos, solo vibes 💭",
                "No puedo identificarme con esto en absoluto 🙃",
                "Mi rutina diaria resumida 📅",
                "Si sabes, sabes 😉",
                "Viviendo este momento 💖"
            ],
            'de': [
                "POV: Du lebst dein bestes Leben ✨",
                "Das trifft anders, wenn man allein ist 💫",
                "Sag mir, dass ich nicht der Einzige bin, der das macht 😂",
                "Wenn man endlich das perfekte Outfit findet 👗",
                "Hauptcharakter-Energie aktiviert 🌟",
                "Keine Gedanken, nur Vibes 💭",
                "Ich kann mich damit überhaupt nicht identifizieren 🙃",
                "Meine tägliche Routine zusammengefasst 📅",
                "Wenn du weißt, weißt du 😉",
                "Lebe für diesen Moment 💖"
            ],
            'pt': [
                "POV: Você está vivendo sua melhor vida ✨",
                "Isso bate diferente quando você está sozinho 💫",
                "Me diga que não sou o único que faz isso 😂",
                "Quando você finalmente encontra o outfit perfeito 👗",
                "Energia de protagonista ativada 🌟",
                "Sem pensamentos, apenas vibes 💭",
                "Não consigo me identificar com isso de jeito nenhum 🙃",
                "Minha rotina diária resumida 📅",
                "Se você sabe, você sabe 😉",
                "Vivendo este momento 💖"
            ],
            'it': [
                "POV: Stai vivendo la tua vita migliore ✨",
                "Colpisce diversamente quando sei da solo 💫",
                "Dimmi che non sono l'unico a farlo 😂",
                "Quando finalmente trovi l'outfit perfetto 👗",
                "Energia da protagonista attivata 🌟",
                "Nessun pensiero, solo vibes 💭",
                "Non riesco ad identificarmi per nulla 🙃",
                "La mia routine quotidiana riassunta 📅",
                "Se sai, sai 😉",
                "Vivendo questo momento 💖"
            ],
            'ar': [
                "نقطة الوجه: تعيش حياتك الأفضل ✨",
                "هذا يؤثر بشكل مختلف عندما تكون وحيدًا 💫",
                "قل لي أنني لست الوحيد الذي يفعل هذا 😂",
                "عندما تجد الزي المثالي أخيرًا 👗",
                "طاقة البطل الرئيسي مفعلة 🌟",
                "لا أفكار، فقط إيجابيات 💭",
                "لا يمكنني التعرف على هذا إطلاقًا 🙃",
                "روتيني اليومي باختصار 📅",
                "إذا كنت تعرف، أنت تعرف 😉",
                "أعيش لهذا اللحظة 💖"
            ],
            'ja': [
                "POV: 最高の人生を送っている ✨",
                "一人の時は違う感じがする 💫",
                "私だけじゃないと言って 😂",
                "完璧な outfit を見つけた時 👗",
                "主人公エネルギー発動 🌟",
                "考えなし、ただバイブス 💭",
                "全く共感できない 🙃",
                "私の日課を要約 📅",
                "わかる人はわかる 😉",
                "この瞬間のために生きている 💖"
            ],
            'ko': [
                "POV: 최고의 삶을 살고 있어 ✨",
                "혼자일 때는 다르게 느껴져 💫",
                "나만 이러는 게 아니라고 말해줘 😂",
                "드디어 완벽한 outfit을 찾았을 때 👗",
                "주인공 에너지 활성화 🌟",
                "생각 없이 그냥 분위기 💭",
                "전혀 공감 안 돼 🙃",
                "나의 일상 요약 📅",
                "아는 사람은 알아 😉",
                "이 순간을 위해 살고 있어 💖"
            ],
            'zh': [
                "POV: 过着最好的生活 ✨",
                "一个人的时候感觉不一样 💫",
                "告诉我不是只有我会这样 😂",
                "终于找到完美的穿搭时 👗",
                "主角能量激活 🌟",
                "没想法，只是氛围感 💭",
                "完全无法共情 🙃",
                "我的日常总结 📅",
                "懂的都懂 😉",
                "为了这一刻而活 💖"
            ]
        }
        
        # Multi-language system prompts for Groq
        self.system_prompts = {
            'en': "TikTok creator. Short captions, emojis, engaging. Max 100 chars. English.",
            'fr': "Créateur TikTok. Légendes courtes, emojis, engageantes. Max 100 caractères. Français.",
            'es': "Creador de TikTok. Lendas cortas, emojis, atractivas. Max 100 caracteres. Español.",
            'de': "TikTok-Ersteller. Kurze Bildunterschriften, Emojis, ansprechend. Max 100 Zeichen. Deutsch.",
            'pt': "Criador TikTok. Legendas curtas, emojis, envolventes. Max 100 caracteres. Português.",
            'it': "Creatore TikTok. Didascalie brevi, emoji, coinvolgenti. Max 100 caratteri. Italiano.",
            'ar': "منشئ TikTok. تعليقات قصيرة، رموز تعبيرية، جذابة. Max 100 حرف. العربية.",
            'ja': "TikTokクリエイター。短いキャプション、絵文字、魅力的。最大100文字。日本語。",
            'ko': "TikTok 크리에이터. 짧은 캡션, 이모지, 매력적. 최대 100자. 한국어.",
            'zh': "TikTok创作者。简短标题，表情符号，吸引人。最多100字。中文。"
        }
        
        # Multi-language user prompts
        self.user_prompts = {
            'en': "Short TikTok caption, max 100 chars, trendy with emoji",
            'fr': "Légende TikTok courte, max 100 caractères, tendance avec emoji",
            'es': "Lenda TikTok corta, max 100 caracteres, tendencia con emoji",
            'de': "Kurze TikTok-Bildunterschrift, max 100 Zeichen, trendig mit Emoji",
            'pt': "Legenda TikTok curta, max 100 caracteres, tendência com emoji",
            'it': "Didascalia TikTok breve, max 100 caratteri, tendenza con emoji",
            'ar': "تعليق TikTok قصير، max 100 حرف، رائج مع رموز تعبيرية",
            'ja': "短いTikTokキャプション、最大100文字、トレンド絵文字",
            'ko': "짧은 TikTok 캡션, 최대 100자, 트렌드 이모지",
            'zh': "简短TikTok标题，最多100字，趋势表情符号"
        }
    
    def detect_language(self, bio: str = None, url: str = None, username: str = None) -> str:
        """Detect language from bio (preferred), then URL/username"""
        if bio:
            detected = LanguageDetector.detect_from_bio(bio)
            if detected != 'en':
                return detected
        if url:
            detected = LanguageDetector.detect_from_url(url)
            if detected != 'en':
                return detected
        if username:
            return LanguageDetector.detect_from_username(username)
        return 'en'  # Default to English
    
    def generate_caption(self, media_info: dict = None, url: str = None, username: str = None, bio: str = None, preferred_language: str = 'auto') -> str:
        """Generate a realistic caption for TikTok media with minimal token usage"""
        if not self.api_key:
            return self._get_random_caption(preferred_language)
        
        # Detect language from bio first, then url/username
        if preferred_language == 'auto':
            detected_lang = self.detect_language(bio, url, username)
            lang = detected_lang if detected_lang in self.caption_templates else 'en'
        else:
            lang = preferred_language if preferred_language in self.caption_templates else 'en'
        
        # Use cache if available to minimize API calls
        cache_key = f"{lang}_{str(media_info) if media_info else 'default'}"
        if cache_key in self.caption_cache:
            return self.caption_cache[cache_key]
        
        # For unsupported languages, use pre-made templates directly (no API call)
        if lang not in self.system_prompts:
            return self._get_random_caption(lang)
        
        try:
            import random
            
            # Get language-specific prompts
            system_prompt = self.system_prompts.get(lang, self.system_prompts['en'])
            user_prompt = self.user_prompts.get(lang, self.user_prompts['en'])
            
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            
            # Token-optimized configuration
            data = {
                "model": "llama3-8b-8192",  # Using smaller model for efficiency
                "messages": [
                    {
                        "role": "system",
                        "content": system_prompt
                    },
                    {
                        "role": "user", 
                        "content": user_prompt
                    }
                ],
                "max_tokens": 50,  # Reduced from 100 to minimize token usage
                "temperature": 0.7
            }
            
            response = requests.post(self.base_url, headers=headers, json=data, timeout=15)
            
            if response.status_code == 200:
                result = response.json()
                caption = result['choices'][0]['message']['content'].strip()
                # Clean up the caption
                caption = caption.replace('"', '').replace("'", "")
                if len(caption) > 100:
                    caption = caption[:97] + "..."
                
                # Cache the result
                self.caption_cache[cache_key] = caption
                return caption if caption else self._get_random_caption(lang)
            else:
                print(f"Groq API error: {response.status_code}")
                return self._get_random_caption(lang)
                
        except requests.exceptions.Timeout:
            print("Groq API timeout - using fallback")
            return self._get_random_caption(lang)
        except requests.exceptions.RequestException as e:
            print(f"Groq API request error: {e}")
            return self._get_random_caption(lang)
        except Exception as e:
            print(f"Error generating caption with Groq: {e}")
            return self._get_random_caption(lang)
    
    def _get_random_caption(self, language: str = 'en') -> str:
        """Get a random pre-made caption in the specified language (no API call)"""
        import random
        templates = self.caption_templates.get(language, self.caption_templates['en'])
        return random.choice(templates)
    
    def is_available(self) -> bool:
        """Check if Groq API is properly configured"""
        return bool(self.api_key)
    
    def clear_cache(self):
        """Clear the caption cache"""
        self.caption_cache.clear()


class CacheManager:
    """Manages cache to control memory usage"""
    
    def __init__(self, max_memory_mb: int = 240):
        self.cache: List[Any] = []
        self.max_memory_mb = max_memory_mb
        self._running = True
    
    def add_to_cache(self, item: Any):
        """Add item to cache"""
        self.cache.append(item)
        self.check_memory_usage()
    
    def check_memory_usage(self):
        """Check memory usage and clear cache if needed"""
        try:
            import psutil
            process = psutil.Process()
            memory_usage_mb = process.memory_info().rss / (1024 * 1024)
            
            if memory_usage_mb > self.max_memory_mb:
                self.clear_cache()
                import gc
                gc.collect()
        except ImportError:
            pass
        except Exception as e:
            print(f"Error checking memory usage: {e}")
    
    def clear_cache(self):
        """Clear the cache"""
        self.cache.clear()
        print("Cache cleared to manage memory usage.")


@dataclass
class VideoData:
    """Data class for video information"""
    url: str = ""
    images: List[str] = field(default_factory=list)
    id: str = ""
    avatar_urls: List[str] = field(default_factory=list)
    gif_avatar_urls: List[str] = field(default_factory=list)
    name: str = ""
    bio: str = ""  # User bio for language detection


class TikTokDownloader:
    """Main TikTok Downloader class"""
    
    def __init__(self):
        self.settings_manager = SettingsManager()
        self.log_manager = LogManager(
            enable_logs=self.settings_manager.settings.enable_download_logs,
            enable_json_logs=self.settings_manager.settings.enable_json_logs
        )
        self.cache_manager = CacheManager()
        self.download_folder = Path(self.settings_manager.settings.last_download_folder)
        self.cancellation_token = threading.Event()
        self.is_paused = False
        self.pause_event = threading.Event()
        
        # Initialize Groq caption generator
        self.groq_generator = GroqCaptionGenerator(
            api_key=self.settings_manager.settings.groq_api_key
        )
        
        # Create download folder if it doesn't exist
        self.download_folder.mkdir(parents=True, exist_ok=True)
        
        # Initialize logging
        self.log_manager.initialize_logging()
        
        # Setup GUI
        self.setup_gui()
    
    def setup_gui(self):
        """Setup the main GUI window"""
        self.root = tk.Tk()
        self.root.title("TikTok Downloader - Python Version")
        self.root.geometry("800x600")
        
        # Create main frame
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Configure grid weights
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        
        # Download option selection
        ttk.Label(main_frame, text="Download Option:").grid(row=0, column=0, sticky=tk.W, pady=5)
        self.download_option = ttk.Combobox(main_frame, values=[
            "Single Video/Image Download",
            "Mass Download by Username",
            "Mass Download from Text File Links",
            "HD Download Video/Image",
            "HD Download From Text File Links",
            "HD Mass Download by Username"
        ], state="readonly")
        self.download_option.grid(row=0, column=1, sticky=(tk.W, tk.E), pady=5)
        self.download_option.set(self.settings_manager.settings.last_download_option)
        self.download_option.bind("<<ComboboxSelected>>", self.on_option_changed)
        
        # URL input
        ttk.Label(main_frame, text="URL/Username/File Path:").grid(row=1, column=0, sticky=tk.W, pady=5)
        self.url_entry = ttk.Entry(main_frame)
        self.url_entry.grid(row=1, column=1, sticky=(tk.W, tk.E), pady=5)
        
        # Browse button for text file option
        self.browse_button = ttk.Button(main_frame, text="Browse", command=self.browse_file)
        self.browse_button.grid(row=1, column=2, sticky=tk.W, pady=5)
        
        # Options frame
        options_frame = ttk.LabelFrame(main_frame, text="Options", padding="5")
        options_frame.grid(row=2, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=10)
        
        # Watermark options
        self.with_watermark_var = tk.BooleanVar(value=False)
        self.with_watermark_cb = ttk.Checkbutton(
            options_frame, text="With Watermark", 
            variable=self.with_watermark_var,
            command=self.on_watermark_changed
        )
        self.with_watermark_cb.grid(row=0, column=0, sticky=tk.W)
        
        self.no_watermark_var = tk.BooleanVar(value=False)
        self.no_watermark_cb = ttk.Checkbutton(
            options_frame, text="No Watermark", 
            variable=self.no_watermark_var
        )
        self.no_watermark_cb.grid(row=0, column=1, sticky=tk.W)
        self.no_watermark_cb.state(['disabled'])
        
        # Avatar download option
        self.download_avatars_var = tk.BooleanVar(value=False)
        self.download_avatars_cb = ttk.Checkbutton(
            options_frame, text="Download Avatars", 
            variable=self.download_avatars_var
        )
        self.download_avatars_cb.grid(row=0, column=2, sticky=tk.W)
        
        # Groq API Section
        groq_frame = ttk.LabelFrame(main_frame, text="AI Caption Generation (Groq API)", padding="5")
        groq_frame.grid(row=2, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=10)
        
        # Enable Groq captions
        self.enable_groq_var = tk.BooleanVar(value=self.settings_manager.settings.enable_groq_captions)
        self.enable_groq_cb = ttk.Checkbutton(
            groq_frame, text="Enable AI Captions", 
            variable=self.enable_groq_var,
            command=self.update_groq_status
        )
        self.enable_groq_cb.grid(row=0, column=0, sticky=tk.W, padx=5)
        
        # Language selector
        ttk.Label(groq_frame, text="Language:").grid(row=0, column=1, sticky=tk.W, padx=5)
        self.language_var = tk.StringVar(value=self.settings_manager.settings.preferred_language)
        language_options = ['Auto-detect', 'English', 'French', 'Spanish', 'German', 'Portuguese', 'Italian', 'Arabic', 'Japanese', 'Korean', 'Chinese']
        self.language_combo = ttk.Combobox(groq_frame, textvariable=self.language_var, values=language_options, state="readonly", width=12)
        self.language_combo.grid(row=0, column=2, sticky=tk.W, padx=5)
        self.language_combo.set(self._get_language_display_name(self.settings_manager.settings.preferred_language))
        self.language_combo.bind("<<ComboboxSelected>>", self.on_language_change)
        
        # Groq API Key entry
        ttk.Label(groq_frame, text="API Key:").grid(row=1, column=0, sticky=tk.W, padx=5)
        self.groq_api_var = tk.StringVar(value=self.settings_manager.settings.groq_api_key)
        self.groq_api_entry = ttk.Entry(groq_frame, textvariable=self.groq_api_var, show="*", width=25)
        self.groq_api_entry.grid(row=1, column=1, sticky=tk.W, padx=5)
        
        # Show/Hide API Key button
        self.toggle_api_button = ttk.Button(groq_frame, text="👁", width=3, command=self.toggle_api_visibility)
        self.toggle_api_button.grid(row=1, column=2, sticky=tk.W, padx=5)
        
        # Save API Key button
        self.save_api_button = ttk.Button(groq_frame, text="Save API", command=self.save_groq_api)
        self.save_api_button.grid(row=1, column=3, sticky=tk.W, padx=5)
        
        # API Status indicator
        self.api_status_label = ttk.Label(groq_frame, text="API: Not configured", foreground="gray")
        self.api_status_label.grid(row=2, column=0, columnspan=4, sticky=tk.W, pady=5)
        
        # Update initial status
        self.update_groq_status()
        
        # Download button
        self.download_button = ttk.Button(main_frame, text="Download", command=self.start_download)
        self.download_button.grid(row=4, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=10)
        
        # Progress bar
        self.progress = ttk.Progressbar(main_frame, mode='determinate')
        self.progress.grid(row=5, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=5)
        
        # Output text box
        ttk.Label(main_frame, text="Output:").grid(row=6, column=0, sticky=tk.W, pady=5)
        self.output_text = scrolledtext.ScrolledText(main_frame, height=15, state='disabled')
        self.output_text.grid(row=7, column=0, columnspan=3, sticky=(tk.W, tk.E, tk.N, tk.S), pady=5)
        
        # Control buttons
        control_frame = ttk.Frame(main_frame)
        control_frame.grid(row=8, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=10)
        
        self.pause_button = ttk.Button(control_frame, text="||", command=self.toggle_pause, width=5)
        self.pause_button.grid(row=0, column=0, padx=5)
        
        self.stop_button = ttk.Button(control_frame, text="Stop", command=self.stop_download, width=10)
        self.stop_button.grid(row=0, column=1, padx=5)
        
        # Menu bar
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        
        # File menu
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="File", menu=file_menu)
        file_menu.add_command(label="Change Download Folder", command=self.change_download_folder)
        file_menu.add_separator()
        file_menu.add_command(label="Settings", command=self.open_settings)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.root.quit)
        
        # Help menu
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Help", menu=help_menu)
        help_menu.add_command(label="About", command=self.show_about)
        
        # Configure main frame grid weights
        main_frame.rowconfigure(6, weight=1)
        
        # Update browse button visibility based on selection
        self.on_option_changed(None)
    
    def on_option_changed(self, event):
        """Handle download option change"""
        option = self.download_option.get()
        if "Text File" in option:
            self.browse_button.state(['!disabled'])
        else:
            self.browse_button.state(['disabled'])
    
    def on_watermark_changed(self):
        """Handle watermark checkbox change"""
        if self.with_watermark_var.get():
            self.no_watermark_cb.state(['!disabled'])
        else:
            self.no_watermark_cb.state(['disabled'])
            self.no_watermark_var.set(False)
    
    def browse_file(self):
        """Browse for text file"""
        file_path = filedialog.askopenfilename(
            title="Select Text File",
            initialdir=self.settings_manager.settings.last_browsing_path,
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
        )
        if file_path:
            self.url_entry.insert(0, file_path)
            self.settings_manager.settings.last_browsing_path = str(Path(file_path).parent)
            self.settings_manager.save_settings()
    
    def change_download_folder(self):
        """Change download folder"""
        folder_path = filedialog.askdirectory(
            title="Select Download Folder",
            initialdir=str(self.download_folder)
        )
        if folder_path:
            self.download_folder = Path(folder_path)
            self.settings_manager.settings.last_download_folder = str(folder_path)
            self.settings_manager.save_settings()
            self.append_output(f"Download folder changed to: {folder_path}")
    
    def open_settings(self):
        """Open settings dialog"""
        settings_window = tk.Toplevel(self.root)
        settings_window.title("Settings")
        settings_window.geometry("500x450")
        
        # Enable download logs
        ttk.Label(settings_window, text="Enable Download Logs:").pack(pady=5)
        enable_logs_var = tk.BooleanVar(value=self.settings_manager.settings.enable_download_logs)
        ttk.Checkbutton(settings_window, variable=enable_logs_var).pack()
        
        # Enable JSON logs
        ttk.Label(settings_window, text="Enable JSON Logs:").pack(pady=5)
        enable_json_var = tk.BooleanVar(value=self.settings_manager.settings.enable_json_logs)
        ttk.Checkbutton(settings_window, variable=enable_json_var).pack()
        
        # Custom browser path
        ttk.Label(settings_window, text="Custom Browser Path:").pack(pady=5)
        browser_path_var = tk.StringVar(value=self.settings_manager.settings.custom_browser_path)
        ttk.Entry(settings_window, textvariable=browser_path_var).pack(pady=5)
        
        # Groq API Section
        ttk.Separator(settings_window, orient='horizontal').pack(fill='x', pady=10)
        ttk.Label(settings_window, text="Groq API Settings", font=('TkDefaultFont', 10, 'bold')).pack(pady=5)
        
        # Enable Groq captions
        ttk.Label(settings_window, text="Enable AI Caption Generation (Groq):").pack(pady=5)
        enable_groq_var = tk.BooleanVar(value=self.settings_manager.settings.enable_groq_captions)
        ttk.Checkbutton(settings_window, variable=enable_groq_var).pack()
        
        # Groq API Key
        ttk.Label(settings_window, text="Groq API Key:").pack(pady=5)
        groq_api_var = tk.StringVar(value=self.settings_manager.settings.groq_api_key)
        groq_entry = ttk.Entry(settings_window, textvariable=groq_api_var, show="*", width=40)
        groq_entry.pack(pady=5)
        
        # Show/Hide API Key button
        def toggle_api_visibility():
            if groq_entry.cget('show') == '*':
                groq_entry.config(show='')
            else:
                groq_entry.config(show='*')
        
        ttk.Button(settings_window, text="Show/Hide API Key", command=toggle_api_visibility).pack(pady=5)
        
        # Groq info
        info_text = "Get your free API key from: https://console.groq.com/\n" \
                   "Used to generate realistic captions when none are found."
        ttk.Label(settings_window, text=info_text, font=('TkDefaultFont', 8), foreground='gray').pack(pady=5)
        
        # Language preference
        ttk.Label(settings_window, text="Preferred Language:").pack(pady=5)
        language_options = ['Auto-detect', 'English', 'French', 'Spanish', 'German', 'Portuguese', 'Italian', 'Arabic', 'Japanese', 'Korean', 'Chinese']
        settings_language_var = tk.StringVar(value=self._get_language_display_name(self.settings_manager.settings.preferred_language))
        settings_language_combo = ttk.Combobox(settings_window, textvariable=settings_language_var, values=language_options, state="readonly", width=20)
        settings_language_combo.pack(pady=5)
        
        def save_settings():
            self.settings_manager.settings.enable_download_logs = enable_logs_var.get()
            self.settings_manager.settings.enable_json_logs = enable_json_var.get()
            self.settings_manager.settings.custom_browser_path = browser_path_var.get()
            self.settings_manager.settings.enable_groq_captions = enable_groq_var.get()
            self.settings_manager.settings.groq_api_key = groq_api_var.get()
            
            # Convert language display name to code
            lang_display = settings_language_var.get()
            lang_map = {
                'Auto-detect': 'auto',
                'English': 'en',
                'French': 'fr',
                'Spanish': 'es',
                'German': 'de',
                'Portuguese': 'pt',
                'Italian': 'it',
                'Arabic': 'ar',
                'Japanese': 'ja',
                'Korean': 'ko',
                'Chinese': 'zh'
            }
            self.settings_manager.settings.preferred_language = lang_map.get(lang_display, 'auto')
            
            self.settings_manager.save_settings()
            self.log_manager.enable_logs = enable_logs_var.get()
            self.log_manager.enable_json_logs = enable_json_var.get()
            
            # Update Groq generator
            self.groq_generator = GroqCaptionGenerator(api_key=groq_api_var.get())
            
            # Update main interface language selector
            self.language_var.set(lang_display)
            self.update_groq_status()
            
            settings_window.destroy()
            self.append_output("Settings saved successfully")
        
        ttk.Button(settings_window, text="Save", command=save_settings).pack(pady=20)
    
    def update_groq_status(self):
        """Update the Groq API status indicator"""
        api_key = self.groq_api_var.get().strip()
        is_enabled = self.enable_groq_var.get()
        
        if not api_key:
            self.api_status_label.config(text="API: No key provided", foreground="gray")
        elif not is_enabled:
            self.api_status_label.config(text="API: Configured but disabled", foreground="orange")
        else:
            lang = self._get_language_code()
            self.api_status_label.config(text=f"API: Ready ✓ ({lang.upper()})", foreground="green")
    
    def _get_language_display_name(self, lang_code: str) -> str:
        """Convert language code to display name"""
        lang_map = {
            'auto': 'Auto-detect',
            'en': 'English',
            'fr': 'French', 
            'es': 'Spanish',
            'de': 'German',
            'pt': 'Portuguese',
            'it': 'Italian',
            'ar': 'Arabic',
            'ja': 'Japanese',
            'ko': 'Korean',
            'zh': 'Chinese'
        }
        return lang_map.get(lang_code, 'Auto-detect')
    
    def _get_language_code(self) -> str:
        """Convert display name to language code"""
        display_name = self.language_var.get()
        lang_map = {
            'Auto-detect': 'auto',
            'English': 'en',
            'French': 'fr',
            'Spanish': 'es',
            'German': 'de',
            'Portuguese': 'pt',
            'Italian': 'it',
            'Arabic': 'ar',
            'Japanese': 'ja',
            'Korean': 'ko',
            'Chinese': 'zh'
        }
        return lang_map.get(display_name, 'auto')
    
    def on_language_change(self, event):
        """Handle language selection change"""
        self.update_groq_status()
    
    def toggle_api_visibility(self):
        """Toggle API key visibility"""
        if self.groq_api_entry.cget('show') == '*':
            self.groq_api_entry.config(show='')
        else:
            self.groq_api_entry.config(show='*')
    
    def save_groq_api(self):
        """Save Groq API settings"""
        api_key = self.groq_api_var.get().strip()
        is_enabled = self.enable_groq_var.get()
        language = self._get_language_code()
        
        # Update settings
        self.settings_manager.settings.groq_api_key = api_key
        self.settings_manager.settings.enable_groq_captions = is_enabled
        self.settings_manager.settings.preferred_language = language
        self.settings_manager.save_settings()
        
        # Update Groq generator
        self.groq_generator = GroqCaptionGenerator(api_key=api_key)
        
        # Update status
        self.update_groq_status()
        
        # Show confirmation
        if api_key:
            lang_display = self._get_language_display_name(language)
            self.append_output(f"Groq API {'enabled' if is_enabled else 'configured but disabled'} ✓ ({lang_display})")
        else:
            self.append_output("Groq API key cleared")
    
    def show_about(self):
        """Show about dialog"""
        about_text = """
TikTok Downloader - Python Version
Converted from C# application

Features:
- Download single videos/images
- Mass download by username
- Mass download from text file
- HD quality downloads
- Download with/without watermark
- Download profile avatars
- Mobile link support

Python Version with tkinter GUI
"""
        messagebox.showinfo("About TikTok Downloader", about_text)
    
    def append_output(self, text: str):
        """Append text to output box"""
        self.output_text.config(state='normal')
        self.output_text.insert(tk.END, text + "\n")
        self.output_text.see(tk.END)
        self.output_text.config(state='disabled')
        self.root.update_idletasks()
    
    def toggle_pause(self):
        """Toggle pause/resume"""
        if self.is_paused:
            self.is_paused = False
            self.pause_event.set()
            self.pause_button.config(text="||")
            self.append_output("Download resumed")
        else:
            self.is_paused = True
            self.pause_event.clear()
            self.pause_button.config(text="▶")
            self.append_output("Download paused")
    
    def stop_download(self):
        """Stop the download"""
        self.cancellation_token.set()
        if self.is_paused:
            self.toggle_pause()
        self.append_output("Download stopped")
        self.log_manager.log_message("Download stopped by user")
    
    def start_download(self):
        """Start the download process"""
        # Reset cancellation token
        self.cancellation_token.clear()
        self.is_paused = False
        self.pause_event.set()
        
        # Clear output
        self.output_text.config(state='normal')
        self.output_text.delete(1.0, tk.END)
        self.output_text.config(state='disabled')
        self.progress['value'] = 0
        
        # Save current option
        self.settings_manager.settings.last_download_option = self.download_option.get()
        self.settings_manager.save_settings()
        
        # Start download in thread
        option = self.download_option.get()
        thread = threading.Thread(target=self._run_download, args=(option,), daemon=True)
        thread.start()
    
    def _run_download(self, option: str):
        """Run download in thread"""
        try:
            if option == "Single Video/Image Download":
                self.single_media_download()
            elif option == "Mass Download by Username":
                asyncio.run(self.mass_download_by_username())
            elif option == "Mass Download from Text File Links":
                self.download_from_text_file()
            elif option == "HD Download Video/Image":
                asyncio.run(self.hd_single_media_download())
            elif option == "HD Download From Text File Links":
                asyncio.run(self.hd_download_from_text_file())
            elif option == "HD Mass Download by Username":
                asyncio.run(self.hd_mass_download_by_username())
        except Exception as e:
            self.append_output(f"Error: {str(e)}")
            self.log_manager.log_error(str(e))
    
    def check_pause(self):
        """Check if download is paused"""
        if self.is_paused:
            self.pause_event.wait()
    
    def check_cancellation(self):
        """Check if download is cancelled"""
        if self.cancellation_token.is_set():
            raise Exception("Download cancelled")
    
    def get_media_id(self, url: str) -> Optional[str]:
        """Extract media ID from TikTok URL"""
        try:
            # Handle short URLs
            if "vm.tiktok.com" in url or "vt.tiktok.com" in url:
                url = self.get_redirect_url(url)
            
            # Extract media ID from URL
            if "/video/" in url:
                match = re.search(r'/video/(\d+)', url)
                if match:
                    return match.group(1)
            elif "/photo/" in url:
                match = re.search(r'/photo/(\d+)', url)
                if match:
                    return match.group(1)
            
            return None
        except Exception as e:
            self.log_manager.log_error(f"Error extracting media ID: {str(e)}")
            return None
    
    def get_redirect_url(self, url: str) -> str:
        """Get redirect URL from short URL"""
        try:
            response = requests.get(url, allow_redirects=False, timeout=10)
            if response.status_code in (301, 302, 303, 307, 308):
                return response.headers.get('Location', url)
            return url
        except Exception as e:
            self.log_manager.log_error(f"Error getting redirect URL: {str(e)}")
            return url
    
    def extract_username_from_url(self, url: str) -> str:
        """Extract username from TikTok URL"""
        try:
            # Handle short URLs
            if "vm.tiktok.com" in url or "vt.tiktok.com" in url:
                url = self.get_redirect_url(url)
            
            # Extract username
            match = re.search(r'@([^/]+)', url)
            if match:
                return match.group(1)
            
            return "Unknown"
        except Exception as e:
            self.log_manager.log_error(f"Error extracting username: {str(e)}")
            return "Unknown"
    
    def get_media(self, url: str, with_watermark: bool = False, no_watermark: bool = True) -> Optional[VideoData]:
        """Get media information from TikTok API"""
        try:
            media_id = self.get_media_id(url)
            if not media_id:
                self.append_output(f"Could not extract media ID from URL: {url}")
                return None
            
            username = self.extract_username_from_url(url)
            
            # Check if already downloaded
            user_folder = self.download_folder / username
            index_file = user_folder / f"{username}_index.txt"
            
            if index_file.exists():
                with open(index_file, 'r', encoding='utf-8') as f:
                    downloaded_ids = set(line.strip() for line in f if line.strip())
                    if media_id in downloaded_ids:
                        self.append_output(f"Media {media_id} already downloaded. Skipping...")
                        return None
            
            # Build API URL
            api_url = f"{TIKTOK_API_URL}?aweme_id={media_id}&iid=7238789370386695942&device_id=7238787983025079814&resolution=1080*2400&channel=googleplay&app_name=musical_ly&version_code=350103&device_platform=android&device_type=Pixel+7&os_version=13"
            
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
            }
            
            response = requests.get(api_url, headers=headers, timeout=30)
            
            if response.status_code == 429:
                self.append_output("Rate limited. Waiting 5 seconds...")
                time.sleep(5)
                return self.get_media(url, with_watermark, no_watermark)
            
            response.raise_for_status()
            
            json_data = response.json()
            self.log_manager.log_json(f"API_Response_{media_id}", json.dumps(json_data, indent=2))
            
            if not json_data.get('aweme_list'):
                self.append_output(f"No media found for ID: {media_id}")
                return None
            
            aweme = json_data['aweme_list'][0]
            
            # Extract media URLs
            video_data = aweme.get('video', {})
            if with_watermark:
                media_url = video_data.get('download_addr', {}).get('url_list', [''])[0]
            else:
                media_url = video_data.get('play_addr', {}).get('url_list', [''])[0]
            
            # Extract images
            images = []
            if 'image_post_info' in aweme:
                for img in aweme['image_post_info'].get('images', []):
                    img_url = img.get('display_image', {}).get('url_list', [''])[0]
                    if img_url:
                        images.append(img_url)
            
            # Extract avatar URLs and bio
            author = aweme.get('author', {})
            avatar_urls = author.get('avatar_medium', {}).get('url_list', [])
            gif_avatar_urls = author.get('video_icon', {}).get('url_list', [])
            unique_id = author.get('unique_id', username)
            bio = author.get('signature', '')  # Extract user bio
            
            if not media_url and not images:
                self.append_output(f"No media URL found for ID: {media_id}")
                return None
            
            return VideoData(
                url=media_url,
                images=images,
                id=media_id,
                avatar_urls=avatar_urls,
                gif_avatar_urls=gif_avatar_urls,
                name=unique_id,
                bio=bio
            )
            
        except Exception as e:
            self.append_output(f"Error getting media: {str(e)}")
            self.log_manager.log_error(f"Error getting media: {str(e)}")
            return None
    
    def download_file(self, url: str, file_path: Path) -> bool:
        """Download file from URL to path"""
        try:
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
            }
            
            response = requests.get(url, headers=headers, stream=True, timeout=30)
            response.raise_for_status()
            
            # Download in chunks
            with open(file_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
                        self.check_pause()
                        self.check_cancellation()
            
            return True
        except Exception as e:
            self.log_manager.log_error(f"Error downloading file: {str(e)}")
            if file_path.exists():
                file_path.unlink()
            return False
    
    def download_media(self, data: VideoData, url: str, with_watermark: bool = False, no_watermark: bool = True):
        """Download media (video or images)"""
        try:
            username = data.name
            user_folder = self.download_folder / username
            user_folder.mkdir(parents=True, exist_ok=True)
            
            index_file = user_folder / f"{username}_index.txt"
            
            # Download video
            if data.url:
                videos_folder = user_folder / "Videos"
                videos_folder.mkdir(exist_ok=True)
                
                video_filename = f"{data.id}.mp4"
                if with_watermark:
                    video_filename = f"{data.id}_watermark.mp4"
                
                video_path = videos_folder / video_filename
                
                if not video_path.exists():
                    self.append_output(f"Downloading video: {video_filename}")
                    if self.download_file(data.url, video_path):
                        self.append_output(f"Downloaded: {video_filename}")
                        self.log_manager.log_download(video_filename, data.url)
                        
                        # Update index
                        with open(index_file, 'a', encoding='utf-8') as f:
                            f.write(f"{data.id}\n")
                    else:
                        self.append_output(f"Failed to download: {video_filename}")
                else:
                    self.append_output(f"Video already exists: {video_filename}")
            
            # Download images
            if data.images:
                images_folder = user_folder / "Images"
                images_folder.mkdir(exist_ok=True)
                
                for i, img_url in enumerate(data.images):
                    img_filename = f"{data.id}_{i}.jpeg"
                    img_path = images_folder / img_filename
                    
                    if not img_path.exists():
                        self.append_output(f"Downloading image: {img_filename}")
                        if self.download_file(img_url, img_path):
                            self.append_output(f"Downloaded: {img_filename}")
                            self.log_manager.log_download(img_filename, img_url)
                            
                            # Update index
                            with open(index_file, 'a', encoding='utf-8') as f:
                                f.write(f"{data.id}_{i}\n")
                        else:
                            self.append_output(f"Failed to download: {img_filename}")
                    else:
                        self.append_output(f"Image already exists: {img_filename}")
            
            # Download avatars if requested
            if self.download_avatars_var.get():
                self.download_avatars(data, url, username)
            
            # Generate and save caption using Groq if enabled
            if self.settings_manager.settings.enable_groq_captions and self.groq_generator.is_available():
                caption_file = user_folder / f"{data.id}_caption.txt"
                if not caption_file.exists():
                    self.append_output("Generating AI caption...")
                    media_info = {
                        'is_image': len(data.images) > 0 and not data.url
                    }
                    
                    # Detect language or use preferred
                    preferred_lang = self.settings_manager.settings.preferred_language
                    generated_caption = self.groq_generator.generate_caption(
                        media_info=media_info,
                        url=url,
                        username=username,
                        bio=data.bio,  # Pass bio for language detection
                        preferred_language=preferred_lang
                    )
                    
                    with open(caption_file, 'w', encoding='utf-8') as f:
                        f.write(generated_caption)
                    
                    self.append_output(f"Generated caption: {generated_caption}")
            
        except Exception as e:
            self.append_output(f"Error downloading media: {str(e)}")
            self.log_manager.log_error(f"Error downloading media: {str(e)}")
    
    def download_media_sequential(self, data: VideoData, url: str, index: int, caption: str, 
                                 with_watermark: bool = False, no_watermark: bool = True, 
                                 user_folder: Path = None):
        """Download media with sequential numbering and caption saving"""
        try:
            if user_folder is None:
                username = data.name
                user_folder = self.download_folder / username
            
            user_folder.mkdir(parents=True, exist_ok=True)
            
            # Save caption to text file
            caption_file = user_folder / f"{index}.txt"
            
            # Use Groq to generate caption if no caption found and Groq is enabled
            final_caption = caption
            if not final_caption or final_caption.strip() == "":
                if (self.settings_manager.settings.enable_groq_captions and 
                    self.groq_generator.is_available()):
                    self.append_output(f"Generating AI caption for media {index}...")
                    media_info = {
                        'is_image': len(data.images) > 0 and not data.url
                    }
                    
                    # Detect language or use preferred
                    preferred_lang = self.settings_manager.settings.preferred_language
                    final_caption = self.groq_generator.generate_caption(
                        media_info=media_info,
                        url=url,
                        username=data.name,
                        bio=data.bio,  # Pass bio for language detection
                        preferred_language=preferred_lang
                    )
                    self.append_output(f"Generated caption: {final_caption}")
                else:
                    final_caption = "No Title"
            
            with open(caption_file, 'w', encoding='utf-8') as f:
                f.write(final_caption)
            
            self.append_output(f"Saved caption to: {caption_file}")
            
            # Download video
            if data.url:
                video_filename = f"{index}.mp4"
                if with_watermark:
                    video_filename = f"{index}_watermark.mp4"
                
                video_path = user_folder / video_filename
                
                if not video_path.exists():
                    self.append_output(f"Downloading video: {video_filename}")
                    if self.download_file(data.url, video_path):
                        self.append_output(f"Downloaded: {video_filename}")
                        self.log_manager.log_download(video_filename, data.url)
                    else:
                        self.append_output(f"Failed to download: {video_filename}")
                else:
                    self.append_output(f"Video already exists: {video_filename}")
            
            # Download images
            if data.images:
                for i, img_url in enumerate(data.images):
                    img_filename = f"{index}_{i}.jpeg"
                    img_path = user_folder / img_filename
                    
                    if not img_path.exists():
                        self.append_output(f"Downloading image: {img_filename}")
                        if self.download_file(img_url, img_path):
                            self.append_output(f"Downloaded: {img_filename}")
                            self.log_manager.log_download(img_filename, img_url)
                    else:
                        self.append_output(f"Image already exists: {img_filename}")
            
            # Download avatars if requested
            if self.download_avatars_var.get():
                self.download_avatars(data, url, data.name)
            
        except Exception as e:
            self.append_output(f"Error downloading media with sequential numbering: {str(e)}")
            self.log_manager.log_error(f"Error downloading media with sequential numbering: {str(e)}")
    
    def download_avatars(self, data: VideoData, url: str, username: str):
        """Download profile avatars"""
        try:
            user_folder = self.download_folder / username
            avatars_folder = user_folder / "Avatars"
            avatars_folder.mkdir(exist_ok=True)
            
            index_file = user_folder / f"{username}_index.txt"
            
            # Download static avatars
            if data.avatar_urls:
                for i, avatar_url in enumerate(data.avatar_urls):
                    avatar_filename = f"{username}_{i}.jpeg"
                    avatar_path = avatars_folder / avatar_filename
                    
                    if not avatar_path.exists():
                        self.append_output(f"Downloading avatar: {avatar_filename}")
                        if self.download_file(avatar_url, avatar_path):
                            self.append_output(f"Downloaded: {avatar_filename}")
                            self.log_manager.log_download(avatar_filename, avatar_url)
                            
                            with open(index_file, 'a', encoding='utf-8') as f:
                                f.write(f"{username}_{i}\n")
            
            # Download GIF avatars
            if data.gif_avatar_urls:
                for i, gif_url in enumerate(data.gif_avatar_urls):
                    gif_filename = f"{username}_GIF_{i}.gif"
                    gif_path = avatars_folder / gif_filename
                    
                    if not gif_path.exists():
                        self.append_output(f"Downloading GIF avatar: {gif_filename}")
                        if self.download_file(gif_url, gif_path):
                            self.append_output(f"Downloaded: {gif_filename}")
                            self.log_manager.log_download(gif_filename, gif_url)
                            
                            with open(index_file, 'a', encoding='utf-8') as f:
                                f.write(f"{username}_GIF_{i}\n")
            
        except Exception as e:
            self.append_output(f"Error downloading avatars: {str(e)}")
            self.log_manager.log_error(f"Error downloading avatars: {str(e)}")
    
    def single_media_download(self):
        """Download single media"""
        try:
            url = self.url_entry.get().strip()
            if not url:
                messagebox.showerror("Error", "Please enter a URL")
                return
            
            self.append_output(f"Processing URL: {url}")
            
            with_watermark = self.with_watermark_var.get()
            no_watermark = self.no_watermark_var.get()
            
            # Default to no watermark if neither is selected
            if not with_watermark and not no_watermark:
                no_watermark = True
            
            data = self.get_media(url, with_watermark, no_watermark)
            if data:
                self.download_media(data, url, with_watermark, no_watermark)
                self.append_output("Download completed!")
            else:
                self.append_output("Failed to get media information")
            
        except Exception as e:
            self.append_output(f"Error: {str(e)}")
            self.log_manager.log_error(str(e))
    
    def download_from_text_file(self):
        """Download media from text file"""
        try:
            file_path = self.url_entry.get().strip()
            if not file_path or not Path(file_path).exists():
                messagebox.showerror("Error", "Please select a valid text file")
                return
            
            with open(file_path, 'r', encoding='utf-8') as f:
                urls = [line.strip() for line in f if line.strip()]
            
            self.append_output(f"Found {len(urls)} URLs in file")
            
            self.progress['maximum'] = len(urls)
            self.progress['value'] = 0
            
            with_watermark = self.with_watermark_var.get()
            no_watermark = self.no_watermark_var.get()
            
            if not with_watermark and not no_watermark:
                no_watermark = True
            
            for i, url in enumerate(urls):
                self.check_pause()
                self.check_cancellation()
                
                self.append_output(f"Processing URL {i+1}/{len(urls)}: {url}")
                
                data = self.get_media(url, with_watermark, no_watermark)
                if data:
                    self.download_media(data, url, with_watermark, no_watermark)
                
                self.progress['value'] = i + 1
                self.root.update_idletasks()
            
            self.append_output("Batch download completed!")
            
        except Exception as e:
            self.append_output(f"Error: {str(e)}")
            self.log_manager.log_error(str(e))
    
    async def mass_download_by_username(self):
        """Mass download by username using browser automation"""
        if not PLAYWRIGHT_AVAILABLE:
            messagebox.showerror("Error", "Playwright is not installed. Please install it with: pip install playwright && playwright install")
            return
        
        try:
            input_text = self.url_entry.get().strip()
            if not input_text:
                messagebox.showerror("Error", "Please enter a username or profile URL")
                return
            
            # Extract username
            if input_text.startswith("https://www.tiktok.com/@"):
                username = input_text.split("@")[-1].split("/")[0]
                base_url = input_text
            else:
                username = input_text
                base_url = f"https://www.tiktok.com/@{username}"
            
            self.append_output(f"Starting mass download for username: {username}")
            
            async with async_playwright() as p:
                # Launch browser
                browser = await p.chromium.launch(headless=False)
                context = await browser.new_context()
                page = await context.new_page()
                
                try:
                    # Navigate to profile
                    await page.goto(base_url, timeout=120000)
                    self.append_output(f"Navigated to: {base_url}")
                    self.append_output("=" * 50)
                    self.append_output("ATTENTION: Please complete the captcha/verification in the browser.")
                    self.append_output("Once you see the TikTok profile page loaded, click OK to continue.")
                    self.append_output("=" * 50)
                    
                    # Wait for user to complete captcha
                    messagebox.showinfo("Captcha Verification", 
                        "Please complete the captcha/verification in the browser window.\n\n"
                        "Once you see the TikTok profile page loaded with videos visible,\n"
                        "click OK to continue scrolling and downloading.")
                    
                    self.append_output("User confirmed captcha completion. Starting to scroll...")
                    
                    # Scroll to load all videos
                    last_height = await page.evaluate("document.body.scrollHeight")
                    scroll_count = 0
                    max_scrolls = 50  # Prevent infinite scrolling
                    
                    while scroll_count < max_scrolls:
                        await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                        await page.wait_for_timeout(3000)
                        
                        new_height = await page.evaluate("document.body.scrollHeight")
                        if new_height == last_height:
                            self.append_output("No new content loaded, scrolling complete.")
                            break
                        last_height = new_height
                        scroll_count += 1
                        self.append_output(f"Scrolling... ({scroll_count})")
                    
                    # Extract video URLs and captions
                    media_data = await page.evaluate("""() => {
                        const results = [];
                        const videos = document.querySelectorAll('a[href*="/video/"]');
                        
                        // Extract user bio from profile page
                        let userBio = '';
                        const bioSelectors = [
                            '[data-e2e="user-bio"]',
                            '[data-e2e="user-desc"]',
                            'h2[class*="DivHeader"]',
                            'div[class*="DivUserBio"]',
                            'span[class*="SpanUserBio"]'
                        ];
                        
                        for (const bioSelector of bioSelectors) {
                            const bioEl = document.querySelector(bioSelector);
                            if (bioEl && bioEl.innerText.trim()) {
                                userBio = bioEl.innerText.trim();
                                break;
                            }
                        }
                        
                        videos.forEach(v => {
                            const url = v.href;
                            // Try multiple methods to find caption
                            let caption = '';
                            
                            // Method 1: Try to find the post container
                            const postContainer = v.closest('[data-e2e="user-post-item"]') || 
                                              v.closest('[data-e2e="recommend-list-item-container"]') ||
                                              v.closest('div[class*="DivItemContainer"]');
                            
                            if (postContainer) {
                                // Try multiple selector options for caption
                                const selectors = [
                                    '[data-e2e="video-desc"]',
                                    '[data-e2e="browse-video-desc"]',
                                    'span[class*="SpanText"]',
                                    'div[class*="DivTextContainer"]',
                                    'h1[class*="DivHeader"]',
                                    'h2[class*="DivHeader"]',
                                    'h3[class*="DivHeader"]'
                                ];
                                
                                for (const selector of selectors) {
                                    const captionEl = postContainer.querySelector(selector);
                                    if (captionEl && captionEl.innerText.trim()) {
                                        caption = captionEl.innerText.trim();
                                        break;
                                    }
                                }
                                
                                // If still no caption, try to get text from the container itself
                                if (!caption) {
                                    const allText = postContainer.innerText;
                                    // Filter out common non-caption text
                                    const lines = allText.split('\\n').filter(line => 
                                        line.trim() && 
                                        !line.includes('views') && 
                                        !line.includes('likes') &&
                                        !line.includes('shares') &&
                                        !line.includes('comments') &&
                                        !line.includes('Reply') &&
                                        !line.match(/^\d+$/) &&
                                        line.length > 5
                                    );
                                    if (lines.length > 0) {
                                        caption = lines[0].trim();
                                    }
                                }
                            }
                            
                            // Method 2: Try to find caption from link text itself
                            if (!caption && v.innerText.trim()) {
                                const text = v.innerText.trim();
                                if (text.length > 5 && !text.includes('tiktok.com')) {
                                    caption = text;
                                }
                            }
                            
                            // Method 3: Try looking at sibling elements
                            if (!caption) {
                                const siblings = Array.from(v.parentElement.children);
                                for (const sibling of siblings) {
                                    if (sibling !== v && sibling.innerText && sibling.innerText.trim().length > 5) {
                                        const text = sibling.innerText.trim();
                                        if (!text.includes('views') && !text.includes('likes')) {
                                            caption = text;
                                            break;
                                        }
                                    }
                                }
                            }
                            
                            if (url && !results.find(r => r.url === url)) {
                                results.push({ url, caption, bio: userBio });
                            }
                        });
                        return results;
                    }""")
                    
                    # Extract image URLs and captions
                    image_data = await page.evaluate("""() => {
                        const results = [];
                        const images = document.querySelectorAll('a[href*="/photo/"]');
                        
                        // Extract user bio from profile page
                        let userBio = '';
                        const bioSelectors = [
                            '[data-e2e="user-bio"]',
                            '[data-e2e="user-desc"]',
                            'h2[class*="DivHeader"]',
                            'div[class*="DivUserBio"]',
                            'span[class*="SpanUserBio"]'
                        ];
                        
                        for (const bioSelector of bioSelectors) {
                            const bioEl = document.querySelector(bioSelector);
                            if (bioEl && bioEl.innerText.trim()) {
                                userBio = bioEl.innerText.trim();
                                break;
                            }
                        }
                        
                        images.forEach(img => {
                            const url = img.href;
                            // Try multiple methods to find caption
                            let caption = '';
                            
                            // Method 1: Try to find the post container
                            const postContainer = img.closest('[data-e2e="user-post-item"]') || 
                                              img.closest('[data-e2e="recommend-list-item-container"]') ||
                                              img.closest('div[class*="DivItemContainer"]');
                            
                            if (postContainer) {
                                // Try multiple selector options for caption
                                const selectors = [
                                    '[data-e2e="video-desc"]',
                                    '[data-e2e="browse-video-desc"]',
                                    'span[class*="SpanText"]',
                                    'div[class*="DivTextContainer"]',
                                    'h1[class*="DivHeader"]',
                                    'h2[class*="DivHeader"]',
                                    'h3[class*="DivHeader"]'
                                ];
                                
                                for (const selector of selectors) {
                                    const captionEl = postContainer.querySelector(selector);
                                    if (captionEl && captionEl.innerText.trim()) {
                                        caption = captionEl.innerText.trim();
                                        break;
                                    }
                                }
                                
                                // If still no caption, try to get text from the container itself
                                if (!caption) {
                                    const allText = postContainer.innerText;
                                    // Filter out common non-caption text
                                    const lines = allText.split('\\n').filter(line => 
                                        line.trim() && 
                                        !line.includes('views') && 
                                        !line.includes('likes') &&
                                        !line.includes('shares') &&
                                        !line.includes('comments') &&
                                        !line.includes('Reply') &&
                                        !line.match(/^\\d+$/) &&
                                        line.length > 5
                                    );
                                    if (lines.length > 0) {
                                        caption = lines[0].trim();
                                    }
                                }
                            }
                            
                            // Method 2: Try to find caption from link text itself
                            if (!caption && img.innerText.trim()) {
                                const text = img.innerText.trim();
                                if (text.length > 5 && !text.includes('tiktok.com')) {
                                    caption = text;
                                }
                            }
                            
                            // Method 3: Try looking at sibling elements
                            if (!caption) {
                                const siblings = Array.from(img.parentElement.children);
                                for (const sibling of siblings) {
                                    if (sibling !== img && sibling.innerText && sibling.innerText.trim().length > 5) {
                                        const text = sibling.innerText.trim();
                                        if (!text.includes('views') && !text.includes('likes')) {
                                            caption = text;
                                            break;
                                        }
                                    }
                                }
                            }
                            
                            if (url && !results.find(r => r.url === url)) {
                                results.push({ url, caption, bio: userBio });
                            }
                        });
                        return results;
                    }""")
                    
                    # Combine and filter media data
                    all_media = media_data + image_data
                    filtered_media = [item for item in all_media if f"@{username}" in item['url']]
                    
                    self.append_output(f"Found {len(filtered_media)} media items with captions")
                    
                    # Save URLs to file
                    links_file = self.download_folder / f"{username}_combined_links.txt"
                    with open(links_file, 'w', encoding='utf-8') as f:
                        for item in filtered_media:
                            f.write(f"{item['url']}\n")
                    
                    self.append_output(f"Saved URLs to: {links_file}")
                    
                    # Download from the collected media data
                    await page.close()
                    await context.close()
                    
                    # Create user folder
                    user_folder = self.download_folder / username
                    user_folder.mkdir(parents=True, exist_ok=True)
                    
                    # Process downloads with sequential numbering
                    with_watermark = self.with_watermark_var.get()
                    no_watermark = self.no_watermark_var.get()
                    
                    if not with_watermark and not no_watermark:
                        no_watermark = True
                    
                    self.progress['maximum'] = len(filtered_media)
                    self.progress['value'] = 0
                    
                    for index, media_item in enumerate(filtered_media, 1):
                        self.check_pause()
                        self.check_cancellation()
                        
                        url = media_item['url']
                        caption = media_item['caption']
                        
                        self.append_output(f"Processing {index}/{len(filtered_media)}: {url}")
                        
                        data = self.get_media(url, with_watermark, no_watermark)
                        if data:
                            # Download with sequential numbering
                            self.download_media_sequential(data, url, index, caption, with_watermark, no_watermark, user_folder)
                        
                        self.progress['value'] = index
                        self.root.update_idletasks()
                    
                    self.append_output("Mass download completed!")
                    
                finally:
                    await browser.close()
                    
        except Exception as e:
            self.append_output(f"Error: {str(e)}")
            self.log_manager.log_error(str(e))
    
    async def hd_single_media_download(self):
        """Download single media in HD quality"""
        try:
            url = self.url_entry.get().strip()
            if not url:
                messagebox.showerror("Error", "Please enter a URL")
                return
            
            self.append_output(f"Processing HD URL: {url}")
            
            # Handle short URLs
            if "vm.tiktok.com" in url or "vt.tiktok.com" in url:
                url = self.get_redirect_url(url)
            
            if "/photo/" in url:
                await self.hd_image_download(url)
            elif "/video/" in url:
                await self.hd_video_download(url)
            else:
                self.append_output("Unsupported URL format")
            
        except Exception as e:
            self.append_output(f"Error: {str(e)}")
            self.log_manager.log_error(str(e))
    
    async def hd_image_download(self, url: str):
        """Download image in HD quality"""
        try:
            # Extract photo ID
            match = re.search(r'/photo/(\d+)', url)
            if not match:
                self.append_output("Could not extract photo ID")
                return
            
            photo_id = match.group(1)
            username = self.extract_username_from_url(url)
            
            # Check if already downloaded
            user_folder = self.download_folder / username
            index_file = user_folder / f"{username}_index.txt"
            
            if index_file.exists():
                with open(index_file, 'r', encoding='utf-8') as f:
                    downloaded_ids = set(line.strip() for line in f if line.strip())
                    if f"{photo_id}_HD" in downloaded_ids:
                        self.append_output(f"Image {photo_id}_HD already downloaded")
                        return
            
            # Use TikWM API for HD images
            api_url = f"{TIKWM_API_URL}?url={url}&hd=1"
            response = requests.get(api_url, timeout=30)
            response.raise_for_status()
            
            data = response.json()
            self.log_manager.log_json(f"HD_API_Response_{photo_id}", json.dumps(data, indent=2))
            
            if data.get('code') != 0:
                self.append_output("API returned error")
                return
            
            media_data = data.get('data', {})
            author = media_data.get('author', {})
            username = author.get('unique_id', username)
            
            user_folder = self.download_folder / username
            images_folder = user_folder / "Images"
            images_folder.mkdir(parents=True, exist_ok=True)
            
            images = media_data.get('images', [])
            if not images:
                self.append_output("No images found in response")
                return
            
            self.append_output(f"Downloading {len(images)} HD images")
            
            for i, img_url in enumerate(images):
                img_filename = f"{photo_id}_{i+1}_HD.jpg"
                img_path = images_folder / img_filename
                
                if not img_path.exists():
                    self.append_output(f"Downloading: {img_filename}")
                    if self.download_file(img_url, img_path):
                        self.append_output(f"Downloaded: {img_filename}")
                        self.log_manager.log_download(img_filename, img_url)
                        
                        with open(index_file, 'a', encoding='utf-8') as f:
                            f.write(f"{photo_id}_{i+1}_HD\n")
            
            # Generate AI caption if enabled
            if self.settings_manager.settings.enable_groq_captions and self.groq_generator.is_available():
                caption_file = user_folder / f"{photo_id}_HD_caption.txt"
                if not caption_file.exists():
                    self.append_output("Generating AI caption...")
                    media_info = {'is_image': True}
                    
                    # Detect language or use preferred
                    preferred_lang = self.settings_manager.settings.preferred_language
                    generated_caption = self.groq_generator.generate_caption(
                        media_info=media_info,
                        url=url,
                        username=username,
                        bio=data.bio,  # Pass bio for language detection
                        preferred_language=preferred_lang
                    )
                    
                    with open(caption_file, 'w', encoding='utf-8') as f:
                        f.write(generated_caption)
                    
                    self.append_output(f"Generated caption: {generated_caption}")
            
            self.append_output("HD image download completed!")
            
        except Exception as e:
            self.append_output(f"Error: {str(e)}")
            self.log_manager.log_error(str(e))
    
    async def hd_video_download(self, url: str):
        """Download video in HD quality"""
        try:
            # Extract video ID
            match = re.search(r'/video/(\d+)', url)
            if not match:
                self.append_output("Could not extract video ID")
                return
            
            video_id = match.group(1)
            username = self.extract_username_from_url(url)
            
            # Check if already downloaded
            user_folder = self.download_folder / username
            index_file = user_folder / f"{username}_index.txt"
            
            if index_file.exists():
                with open(index_file, 'r', encoding='utf-8') as f:
                    downloaded_ids = set(line.strip() for line in f if line.strip())
                    if f"{video_id}_HD" in downloaded_ids:
                        self.append_output(f"Video {video_id}_HD already downloaded")
                        return
            
            # Submit task to TikWM API
            submit_data = {
                'url': url,
                'web': '1'
            }
            
            response = requests.post(TIKWM_HD_SUBMIT_URL, data=submit_data, timeout=30)
            response.raise_for_status()
            
            submit_result = response.json()
            self.log_manager.log_json(f"HD_Submit_Response_{video_id}", json.dumps(submit_result, indent=2))
            
            if submit_result.get('code') != 0:
                self.append_output("Failed to submit HD task")
                return
            
            task_id = submit_result.get('data', {}).get('task_id')
            if not task_id:
                self.append_output("No task ID returned")
                return
            
            # Poll for result
            result_url = f"https://www.tikwm.com/api/video/task/result?task_id={task_id}"
            
            for attempt in range(15):
                await asyncio.sleep(0.5)
                
                response = requests.get(result_url, timeout=30)
                response.raise_for_status()
                
                result = response.json()
                self.log_manager.log_json(f"HD_Result_Response_{video_id}", json.dumps(result, indent=2))
                
                if result.get('code') == 0:
                    data = result.get('data', {})
                    if data.get('status') == 2:
                        detail = data.get('detail', {})
                        video_url = detail.get('play_url')
                        
                        if video_url:
                            user_folder = self.download_folder / username
                            videos_folder = user_folder / "Videos"
                            videos_folder.mkdir(parents=True, exist_ok=True)
                            
                            video_filename = f"{video_id}_HD.mp4"
                            video_path = videos_folder / video_filename
                            
                            self.append_output(f"Downloading HD video: {video_filename}")
                            if self.download_file(video_url, video_path):
                                self.append_output(f"Downloaded: {video_filename}")
                                self.log_manager.log_download(video_filename, video_url)
                                
                                with open(index_file, 'a', encoding='utf-8') as f:
                                    f.write(f"{video_id}_HD\n")
                                
                                # Generate AI caption if enabled
                                if self.settings_manager.settings.enable_groq_captions and self.groq_generator.is_available():
                                    caption_file = user_folder / f"{video_id}_HD_caption.txt"
                                    if not caption_file.exists():
                                        self.append_output("Generating AI caption...")
                                        media_info = {'is_image': False}
                                        
                                        # Detect language or use preferred
                                        preferred_lang = self.settings_manager.settings.preferred_language
                                        generated_caption = self.groq_generator.generate_caption(
                                            media_info=media_info,
                                            url=url,
                                            username=username,
                                            bio=data.bio,  # Pass bio for language detection
                                            preferred_language=preferred_lang
                                        )
                                        
                                        with open(caption_file, 'w', encoding='utf-8') as f:
                                            f.write(generated_caption)
                                        
                                        self.append_output(f"Generated caption: {generated_caption}")
                            else:
                                self.append_output("Failed to download HD video")
                            
                            self.append_output("HD video download completed!")
                            return
            
            self.append_output("HD video processing timed out")
            
        except Exception as e:
            self.append_output(f"Error: {str(e)}")
            self.log_manager.log_error(str(e))
    
    async def hd_download_from_text_file(self):
        """Download HD media from text file"""
        try:
            file_path = self.url_entry.get().strip()
            if not file_path or not Path(file_path).exists():
                messagebox.showerror("Error", "Please select a valid text file")
                return
            
            with open(file_path, 'r', encoding='utf-8') as f:
                urls = [line.strip() for line in f if line.strip()]
            
            self.append_output(f"Found {len(urls)} URLs in file")
            
            self.progress['maximum'] = len(urls)
            self.progress['value'] = 0
            
            for i, url in enumerate(urls):
                self.check_pause()
                self.check_cancellation()
                
                self.append_output(f"Processing URL {i+1}/{len(urls)}: {url}")
                
                # Handle short URLs
                if "vm.tiktok.com" in url or "vt.tiktok.com" in url:
                    url = self.get_redirect_url(url)
                
                if "/photo/" in url:
                    await self.hd_image_download(url)
                elif "/video/" in url:
                    await self.hd_video_download(url)
                
                self.progress['value'] = i + 1
                self.root.update_idletasks()
            
            self.append_output("HD batch download completed!")
            
        except Exception as e:
            self.append_output(f"Error: {str(e)}")
            self.log_manager.log_error(str(e))
    
    async def hd_mass_download_by_username(self):
        """HD mass download by username with captcha wait and sequential numbering"""
        if not PLAYWRIGHT_AVAILABLE:
            messagebox.showerror("Error", "Playwright is not installed. Please install it with: pip install playwright && playwright install")
            return
        
        try:
            input_text = self.url_entry.get().strip()
            if not input_text:
                messagebox.showerror("Error", "Please enter a username or profile URL")
                return
            
            # Extract username
            if input_text.startswith("https://www.tiktok.com/@"):
                username = input_text.split("@")[-1].split("/")[0]
                base_url = input_text
            else:
                username = input_text
                base_url = f"https://www.tiktok.com/@{username}"
            
            self.append_output(f"Starting HD mass download for username: {username}")
            
            async with async_playwright() as p:
                # Launch browser
                browser = await p.chromium.launch(headless=False)
                context = await browser.new_context()
                page = await context.new_page()
                
                try:
                    # Navigate to profile
                    await page.goto(base_url, timeout=120000)
                    self.append_output(f"Navigated to: {base_url}")
                    self.append_output("=" * 50)
                    self.append_output("ATTENTION: Please complete the captcha/verification in the browser.")
                    self.append_output("Once you see the TikTok profile page loaded, click OK to continue.")
                    self.append_output("=" * 50)
                    
                    # Wait for user to complete captcha
                    messagebox.showinfo("Captcha Verification", 
                        "Please complete the captcha/verification in the browser window.\n\n"
                        "Once you see the TikTok profile page loaded with videos visible,\n"
                        "click OK to continue scrolling and downloading.")
                    
                    self.append_output("User confirmed captcha completion. Starting to scroll...")
                    
                    # Scroll to load all videos
                    last_height = await page.evaluate("document.body.scrollHeight")
                    scroll_count = 0
                    max_scrolls = 50  # Prevent infinite scrolling
                    
                    while scroll_count < max_scrolls:
                        await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                        await page.wait_for_timeout(3000)
                        
                        new_height = await page.evaluate("document.body.scrollHeight")
                        if new_height == last_height:
                            self.append_output("No new content loaded, scrolling complete.")
                            break
                        last_height = new_height
                        scroll_count += 1
                        self.append_output(f"Scrolling... ({scroll_count})")
                    
                    # Extract video URLs and captions
                    media_data = await page.evaluate("""() => {
                        const results = [];
                        const videos = document.querySelectorAll('a[href*="/video/"]');
                        videos.forEach(v => {
                            const url = v.href;
                            // Try multiple methods to find caption
                            let caption = '';
                            
                            // Method 1: Try to find the post container
                            const postContainer = v.closest('[data-e2e="user-post-item"]') || 
                                              v.closest('[data-e2e="recommend-list-item-container"]') ||
                                              v.closest('div[class*="DivItemContainer"]');
                            
                            if (postContainer) {
                                // Try multiple selector options for caption
                                const selectors = [
                                    '[data-e2e="video-desc"]',
                                    '[data-e2e="browse-video-desc"]',
                                    'span[class*="SpanText"]',
                                    'div[class*="DivTextContainer"]',
                                    'h1[class*="DivHeader"]',
                                    'h2[class*="DivHeader"]',
                                    'h3[class*="DivHeader"]'
                                ];
                                
                                for (const selector of selectors) {
                                    const captionEl = postContainer.querySelector(selector);
                                    if (captionEl && captionEl.innerText.trim()) {
                                        caption = captionEl.innerText.trim();
                                        break;
                                    }
                                }
                                
                                // If still no caption, try to get text from the container itself
                                if (!caption) {
                                    const allText = postContainer.innerText;
                                    // Filter out common non-caption text
                                    const lines = allText.split('\\n').filter(line => 
                                        line.trim() && 
                                        !line.includes('views') && 
                                        !line.includes('likes') &&
                                        !line.includes('shares') &&
                                        !line.includes('comments') &&
                                        !line.includes('Reply') &&
                                        !line.match(/^\\d+$/) &&
                                        line.length > 5
                                    );
                                    if (lines.length > 0) {
                                        caption = lines[0].trim();
                                    }
                                }
                            }
                            
                            // Method 2: Try to find caption from link text itself
                            if (!caption && v.innerText.trim()) {
                                const text = v.innerText.trim();
                                if (text.length > 5 && !text.includes('tiktok.com')) {
                                    caption = text;
                                }
                            }
                            
                            // Method 3: Try looking at sibling elements
                            if (!caption) {
                                const siblings = Array.from(v.parentElement.children);
                                for (const sibling of siblings) {
                                    if (sibling !== v && sibling.innerText && sibling.innerText.trim().length > 5) {
                                        const text = sibling.innerText.trim();
                                        if (!text.includes('views') && !text.includes('likes')) {
                                            caption = text;
                                            break;
                                        }
                                    }
                                }
                            }
                            
                            if (url && !results.find(r => r.url === url)) {
                                results.push({ url, caption });
                            }
                        });
                        return results;
                    }""")
                    
                    # Extract image URLs and captions
                    image_data = await page.evaluate("""() => {
                        const results = [];
                        const images = document.querySelectorAll('a[href*="/photo/"]');
                        
                        // Extract user bio from profile page
                        let userBio = '';
                        const bioSelectors = [
                            '[data-e2e="user-bio"]',
                            '[data-e2e="user-desc"]',
                            'h2[class*="DivHeader"]',
                            'div[class*="DivUserBio"]',
                            'span[class*="SpanUserBio"]'
                        ];
                        
                        for (const bioSelector of bioSelectors) {
                            const bioEl = document.querySelector(bioSelector);
                            if (bioEl && bioEl.innerText.trim()) {
                                userBio = bioEl.innerText.trim();
                                break;
                            }
                        }
                        
                        images.forEach(img => {
                            const url = img.href;
                            // Try multiple methods to find caption
                            let caption = '';
                            
                            // Method 1: Try to find the post container
                            const postContainer = img.closest('[data-e2e="user-post-item"]') || 
                                              img.closest('[data-e2e="recommend-list-item-container"]') ||
                                              img.closest('div[class*="DivItemContainer"]');
                            
                            if (postContainer) {
                                // Try multiple selector options for caption
                                const selectors = [
                                    '[data-e2e="video-desc"]',
                                    '[data-e2e="browse-video-desc"]',
                                    'span[class*="SpanText"]',
                                    'div[class*="DivTextContainer"]',
                                    'h1[class*="DivHeader"]',
                                    'h2[class*="DivHeader"]',
                                    'h3[class*="DivHeader"]'
                                ];
                                
                                for (const selector of selectors) {
                                    const captionEl = postContainer.querySelector(selector);
                                    if (captionEl && captionEl.innerText.trim()) {
                                        caption = captionEl.innerText.trim();
                                        break;
                                    }
                                }
                                
                                // If still no caption, try to get text from the container itself
                                if (!caption) {
                                    const allText = postContainer.innerText;
                                    // Filter out common non-caption text
                                    const lines = allText.split('\\n').filter(line => 
                                        line.trim() && 
                                        !line.includes('views') && 
                                        !line.includes('likes') &&
                                        !line.includes('shares') &&
                                        !line.includes('comments') &&
                                        !line.includes('Reply') &&
                                        !line.match(/^\\d+$/) &&
                                        line.length > 5
                                    );
                                    if (lines.length > 0) {
                                        caption = lines[0].trim();
                                    }
                                }
                            }
                            
                            // Method 2: Try to find caption from link text itself
                            if (!caption && img.innerText.trim()) {
                                const text = img.innerText.trim();
                                if (text.length > 5 && !text.includes('tiktok.com')) {
                                    caption = text;
                                }
                            }
                            
                            // Method 3: Try looking at sibling elements
                            if (!caption) {
                                const siblings = Array.from(img.parentElement.children);
                                for (const sibling of siblings) {
                                    if (sibling !== img && sibling.innerText && sibling.innerText.trim().length > 5) {
                                        const text = sibling.innerText.trim();
                                        if (!text.includes('views') && !text.includes('likes')) {
                                            caption = text;
                                            break;
                                        }
                                    }
                                }
                            }
                            
                            if (url && !results.find(r => r.url === url)) {
                                results.push({ url, caption, bio: userBio });
                            }
                        });
                        return results;
                    }""")
                    
                    # Combine and filter media data
                    all_media = media_data + image_data
                    filtered_media = [item for item in all_media if f"@{username}" in item['url']]
                    
                    self.append_output(f"Found {len(filtered_media)} media items with captions")
                    
                    # Save URLs to file
                    links_file = self.download_folder / f"{username}_combined_links.txt"
                    with open(links_file, 'w', encoding='utf-8') as f:
                        for item in filtered_media:
                            f.write(f"{item['url']}\n")
                    
                    self.append_output(f"Saved URLs to: {links_file}")
                    
                    # Download from the collected media data
                    await page.close()
                    await context.close()
                    
                    # Create user folder
                    user_folder = self.download_folder / username
                    user_folder.mkdir(parents=True, exist_ok=True)
                    
                    # Process HD downloads with sequential numbering
                    self.progress['maximum'] = len(filtered_media)
                    self.progress['value'] = 0
                    
                    for index, media_item in enumerate(filtered_media, 1):
                        self.check_pause()
                        self.check_cancellation()
                        
                        url = media_item['url']
                        caption = media_item['caption']
                        
                        self.append_output(f"Processing HD {index}/{len(filtered_media)}: {url}")
                        
                        # Handle short URLs
                        if "vm.tiktok.com" in url or "vt.tiktok.com" in url:
                            url = self.get_redirect_url(url)
                        
                        # Save caption first
                        caption_file = user_folder / f"{index}.txt"
                        
                        # Use Groq to generate caption if no caption found and Groq is enabled
                        final_caption = caption
                        if not final_caption or final_caption.strip() == "":
                            if (self.settings_manager.settings.enable_groq_captions and 
                                self.groq_generator.is_available()):
                                self.append_output(f"Generating AI caption for media {index}...")
                                is_image = "/photo/" in url
                                media_info = {
                                    'is_image': is_image
                                }
                                
                                # Detect language or use preferred
                                preferred_lang = self.settings_manager.settings.preferred_language
                                final_caption = self.groq_generator.generate_caption(
                                    media_info=media_info,
                                    url=url,
                                    username=username,
                                    bio=media_item.get('bio', ''),  # Pass bio from media item
                                    preferred_language=preferred_lang
                                )
                                self.append_output(f"Generated caption: {final_caption}")
                            else:
                                final_caption = "No Title"
                        
                        with open(caption_file, 'w', encoding='utf-8') as f:
                            f.write(final_caption)
                        
                        self.append_output(f"Saved caption to: {caption_file}")
                        
                        # Download HD media
                        if "/photo/" in url:
                            await self.hd_image_download_sequential(url, index, user_folder)
                        elif "/video/" in url:
                            await self.hd_video_download_sequential(url, index, user_folder)
                        
                        self.progress['value'] = index
                        self.root.update_idletasks()
                    
                    self.append_output("HD mass download completed!")
                    
                finally:
                    await browser.close()
                    
        except Exception as e:
            self.append_output(f"Error: {str(e)}")
            self.log_manager.log_error(str(e))
    
    async def hd_image_download_sequential(self, url: str, index: int, user_folder: Path):
        """Download HD image with sequential numbering"""
        try:
            # Extract photo ID
            match = re.search(r'/photo/(\d+)', url)
            if not match:
                self.append_output("Could not extract photo ID")
                return
            
            photo_id = match.group(1)
            
            # Check if already downloaded
            if (user_folder / f"{index}.jpg").exists():
                self.append_output(f"Image {index}.jpg already downloaded")
                return
            
            # Use TikWM API for HD images
            api_url = f"{TIKWM_API_URL}?url={url}&hd=1"
            response = requests.get(api_url, timeout=30)
            response.raise_for_status()
            
            data = response.json()
            self.log_manager.log_json(f"HD_API_Response_{photo_id}", json.dumps(data, indent=2))
            
            if data.get('code') != 0:
                self.append_output("API returned error")
                return
            
            media_data = data.get('data', {})
            images = media_data.get('images', [])
            if not images:
                self.append_output("No images found in response")
                return
            
            self.append_output(f"Downloading {len(images)} HD images")
            
            for i, img_url in enumerate(images):
                img_filename = f"{index}.jpg" if i == 0 else f"{index}_{i}.jpg"
                img_path = user_folder / img_filename
                
                if not img_path.exists():
                    self.append_output(f"Downloading: {img_filename}")
                    if self.download_file(img_url, img_path):
                        self.append_output(f"Downloaded: {img_filename}")
                        self.log_manager.log_download(img_filename, img_url)
            
        except Exception as e:
            self.append_output(f"Error: {str(e)}")
            self.log_manager.log_error(str(e))
    
    async def hd_video_download_sequential(self, url: str, index: int, user_folder: Path):
        """Download HD video with sequential numbering"""
        try:
            # Extract video ID
            match = re.search(r'/video/(\d+)', url)
            if not match:
                self.append_output("Could not extract video ID")
                return
            
            video_id = match.group(1)
            
            # Check if already downloaded
            if (user_folder / f"{index}_HD.mp4").exists():
                self.append_output(f"Video {index}_HD.mp4 already downloaded")
                return
            
            # Submit task to TikWM API
            submit_data = {
                'url': url,
                'web': '1'
            }
            
            response = requests.post(TIKWM_HD_SUBMIT_URL, data=submit_data, timeout=30)
            response.raise_for_status()
            
            submit_result = response.json()
            self.log_manager.log_json(f"HD_Submit_Response_{video_id}", json.dumps(submit_result, indent=2))
            
            if submit_result.get('code') != 0:
                self.append_output("Failed to submit HD task")
                return
            
            task_id = submit_result.get('data', {}).get('task_id')
            if not task_id:
                self.append_output("No task ID returned")
                return
            
            # Poll for result
            result_url = f"https://www.tikwm.com/api/video/task/result?task_id={task_id}"
            
            for attempt in range(15):
                await asyncio.sleep(0.5)
                
                response = requests.get(result_url, timeout=30)
                response.raise_for_status()
                
                result = response.json()
                self.log_manager.log_json(f"HD_Result_Response_{video_id}", json.dumps(result, indent=2))
                
                if result.get('code') == 0:
                    data = result.get('data', {})
                    if data.get('status') == 2:
                        detail = data.get('detail', {})
                        video_url = detail.get('play_url')
                        
                        if video_url:
                            video_filename = f"{index}_HD.mp4"
                            video_path = user_folder / video_filename
                            
                            self.append_output(f"Downloading HD video: {video_filename}")
                            if self.download_file(video_url, video_path):
                                self.append_output(f"Downloaded: {video_filename}")
                                self.log_manager.log_download(video_filename, video_url)
                            else:
                                self.append_output("Failed to download HD video")
                            
                            return
            
            self.append_output("HD video processing timed out")
            
        except Exception as e:
            self.append_output(f"Error: {str(e)}")
            self.log_manager.log_error(str(e))
    
    def run(self):
        """Run the application"""
        self.root.mainloop()


def main():
    """Main entry point"""
    app = TikTokDownloader()
    app.run()


if __name__ == "__main__":
    main()