from youtube_transcript_api import YouTubeTranscriptApi
from typing import Optional, List, Dict
import logging
import subprocess
import json
import tempfile
import os
from dotenv import load_dotenv

import threading
import time
import random

logger = logging.getLogger(__name__)

class YouTubeFetcher:
    """Fetches transcripts from YouTube videos with fallback support."""
    
    def __init__(self):
        load_dotenv()
        self.cookies_path = self._find_cookies_file()
        self._check_ytdlp()
        # Global lock to ensure only one YouTube request happens at a time across all threads
        self.lock = threading.Lock()

    def _find_cookies_file(self) -> Optional[str]:
        """Look for cookies.txt in project root."""
        root_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        cookies_path = os.path.join(root_dir, 'cookies.txt')
        if os.path.exists(cookies_path):
            logger.info(f"Found cookies file at: {cookies_path}")
            return cookies_path
        return None

    def _check_ytdlp(self):
        """Check if yt-dlp is available."""
        self.ytdlp_available = False
        self.impersonate_available = False
        try:
            subprocess.run(['yt-dlp', '--version'], capture_output=True, check=True, timeout=5)
            self.ytdlp_available = True
            logger.info("yt-dlp is available as fallback")
            result = subprocess.run(['yt-dlp', '--list-impersonate-targets'], capture_output=True, text=True, timeout=5)
            if "Chrome" in result.stdout:
                self.impersonate_available = True
                logger.info("yt-dlp impersonation is available")
        except:
            logger.warning("yt-dlp not found")

    def fetch_transcript(self, video_id: str) -> Optional[str]:
        """
        Fetches transcript with global locking and strict rate limiting.
        Ensures only one request exists globally and enforces cool-down.
        """
        with self.lock:
            try:
                # 1. Try Primary API
                transcript = self._fetch_with_api(video_id)
                
                # 2. Try Fallback if needed
                if not transcript and self.ytdlp_available:
                    logger.info(f"Falling back to yt-dlp for {video_id}")
                    transcript = self._fetch_with_ytdlp(video_id)
                
                return transcript
                
            finally:
                # 3. Always sleep after an attempt (success or fail) to protect IP
                # This runs while holding the lock, forcing all other threads to wait
                sleep_time = random.uniform(3, 8)
                logger.debug(f"Global Lock: Sleeping for {sleep_time:.2f}s to protect IP...")
                time.sleep(sleep_time)

    def _fetch_with_api(self, video_id: str) -> Optional[str]:
        """Fetch transcript using youtube-transcript-api."""
        try:
            logger.debug(f"Fetching transcript for {video_id} using youtube-transcript-api...")
            
            # The installed version is 1.2.3 which uses instance methods
            # It does not appear to support proxies in fetch()
            api = YouTubeTranscriptApi()
            transcript_list = api.fetch(video_id)
            
            full_text = []
            # Handle return format (list of dicts vs object)
            iterable = transcript_list if isinstance(transcript_list, list) else [transcript_list]
            
            for entry in iterable:
                val = None
                if isinstance(entry, dict):
                    val = entry.get('text')
                elif hasattr(entry, 'text'):
                    val = entry.text
                elif hasattr(entry, 'content'):
                    val = entry.content
                
                if val:
                    full_text.append(val)
                    
            return " ".join(full_text) if full_text else None
            
        except Exception as e:
            logger.debug(f"youtube-transcript-api failed for {video_id}: {e}")
            return None

    def _fetch_with_ytdlp(self, video_id: str) -> Optional[str]:
        """Fetch transcript using yt-dlp."""
        try:
            url = f"https://www.youtube.com/watch?v={video_id}"
            
            # Create temp directory for subtitle file
            with tempfile.TemporaryDirectory() as tmpdir:
                output_template = os.path.join(tmpdir, 'subtitle')
                
                # Run yt-dlp to download subtitles only
                cmd = [
                    'yt-dlp',
                    '--skip-download',  # Don't download video
                    '--write-auto-sub',  # Download auto-generated subs
                    '--write-sub',       # Download manual subs
                    '--sub-lang', 'en',  # Prefer English
                    '--sub-format', 'vtt',  # VTT format
                    '--output', output_template
                ]

                # Add cookies if available
                if self.cookies_path:
                    cmd.extend(['--cookies', self.cookies_path])
                
                # Add impersonation if available AND NO COOKIES? 
                elif self.impersonate_available: 
                     cmd.extend(['--impersonate', 'chrome'])
                
                # Manual Proxy Configuration (Port 59527)
                cmd.extend(['--proxy', 'http://127.0.0.1:59527'])

                cmd.append(url)
                
                result = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    timeout=30
                )
                
                # Find the subtitle file
                subtitle_files = [f for f in os.listdir(tmpdir) if f.endswith('.vtt')]
                
                if not subtitle_files:
                    logger.debug(f"No subtitle file generated by yt-dlp for {video_id}")
                    # Only log stderr on DEBUG to be cleaner, or keep warning if it failed unexpected
                    if result.returncode != 0:
                        logger.warning(f"yt-dlp stderr: {result.stderr}")
                    return None
                
                # Read and parse VTT file
                subtitle_path = os.path.join(tmpdir, subtitle_files[0])
                with open(subtitle_path, 'r', encoding='utf-8') as f:
                    vtt_content = f.read()
                
                # Parse VTT and extract text
                transcript = self._parse_vtt(vtt_content)
                logger.info(f"Successfully fetched transcript via yt-dlp for {video_id}")
                return transcript
                
        except subprocess.TimeoutExpired:
            logger.error(f"yt-dlp timeout for {video_id}")
            return None
        except Exception as e:
            logger.error(f"yt-dlp failed for {video_id}: {e}")
            return None

    def _parse_vtt(self, vtt_content: str) -> str:
        """Parse VTT subtitle file and extract text."""
        lines = vtt_content.split('\n')
        text_lines = []
        
        for line in lines:
            line = line.strip()
            # Skip WEBVTT header, timestamps, and empty lines
            if (line and 
                not line.startswith('WEBVTT') and 
                not '-->' in line and
                not line.isdigit()):
                text_lines.append(line)
        
        return " ".join(text_lines)

    def get_video_id(self, url: str) -> Optional[str]:
        """Extracts video ID from a YouTube URL."""
        if "v=" in url:
            return url.split("v=")[1].split("&")[0]
        elif "youtu.be/" in url:
            return url.split("youtu.be/")[1].split("?")[0]
        elif "/shorts/" in url:
            return url.split("/shorts/")[1].split("?")[0]
        elif "/embed/" in url:
            return url.split("/embed/")[1].split("?")[0]
        return None
