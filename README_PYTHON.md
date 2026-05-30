# TikTok Downloader - Python Version

A complete Python rewrite of the C# TikTok Downloader application with full GUI functionality.

## Features

- ✅ **Download Single Videos & Images** - Download individual TikTok content
- ✅ **Download Videos With or Without Watermark** - Choose your preference
- ✅ **Download Images Without Watermark** - Clean image downloads
- ✅ **Mass Download from Text File** - Batch download from URL lists
- ✅ **Mass Download by Username** - Download all content from a profile
- ✅ **HD Quality Downloads** - High-definition video and image downloads
- ✅ **Download Profile Avatars** - Save user profile pictures
- ✅ **Mobile Links Support** - Handles vm.tiktok.com short URLs
- ✅ **Download Logging** - Track all download activities
- ✅ **Settings Management** - Customizable configuration
- ✅ **Pause/Resume Downloads** - Control download process
- ✅ **Progress Tracking** - Visual progress indicators
- ✅ **AI Caption Generation** - Generate realistic captions using Groq API when none found

## Requirements

- Python 3.8 or higher
- Windows, macOS, or Linux

## Installation

1. **Clone or download this repository**

2. **Install required dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Install Playwright browsers (for mass download functionality):**
   ```bash
   playwright install
   ```

   If you only need basic download features (single downloads, text file downloads), you can skip this step.

## Usage

### Basic Usage

1. **Run the application:**
   ```bash
   python tiktok_downloader.py
   ```

2. **Select Download Option:**
   - Single Video/Image Download
   - Mass Download by Username
   - Mass Download from Text File Links
   - HD Download Video/Image
   - HD Download From Text File Links
   - HD Mass Download by Username

3. **Enter URL or File Path:**
   - For single downloads: Paste TikTok URL (e.g., `https://www.tiktok.com/@user/video/123456789`)
   - For mass downloads: Enter username or profile URL
   - For text file downloads: Browse to select a .txt file with URLs (one per line)

4. **Configure Options:**
   - Check "With Watermark" to download with TikTok watermark
   - Check "No Watermark" for clean downloads
   - Check "Download Avatars" to also save profile pictures

5. **Click Download** to start the process

### Download Options Explained

#### Single Video/Image Download
- Downloads a single TikTok video or image post
- Supports both regular and short URLs (vm.tiktok.com)

#### Mass Download by Username
- Downloads all videos and images from a TikTok profile
- Opens a browser window to scroll through the profile
- **Requires manual captcha completion** - waits for you to solve the captcha before continuing
- **Improved caption extraction** - uses multiple methods to extract captions/descriptions
- Uses sequential numbering (1.mp4, 1.txt, 2.mp4, 2.txt, etc.)
- Files without captions are marked with "No Title"
- Requires Playwright to be installed
- Creates a text file with all found URLs before downloading

#### Mass Download from Text File Links
- Downloads multiple TikTok URLs from a text file
- Each URL should be on a new line
- Supports both video and image URLs

#### HD Download Video/Image
- Downloads videos and images in high definition
- Uses third-party API for HD quality
- May have rate limitations

#### HD Download From Text File Links
- Batch HD download from text file
- Same as mass text file download but in HD quality

#### HD Mass Download by Username
- HD quality mass download from profile
- **Requires manual captcha completion** - waits for you to solve the captcha before continuing
- **Improved caption extraction** - uses multiple methods to extract captions/descriptions
- Uses sequential numbering (1_HD.mp4, 1.txt, 2_HD.mp4, 2.txt, etc.)
- Files without captions are marked with "No Title"
- Combines browser automation with HD download API

### File Organization

#### Single Downloads
Regular downloads maintain the original ID-based naming:
```
TikTokDownloads/
├── @username/
│   ├── Videos/
│   │   ├── video_id.mp4
│   │   └── video_id_HD.mp4
│   ├── Images/
│   │   ├── video_id_0.jpeg
│   │   └── video_id_0_HD.jpg
│   ├── Avatars/
│   │   ├── username_0.jpeg
│   │   └── username_GIF_0.gif
│   ├── video_id_caption.txt  # AI-generated caption (if enabled)
│   ├── video_id_HD_caption.txt  # AI-generated caption for HD (if enabled)
│   └── username_index.txt
```

#### Mass Downloads (by Username)
Mass downloads use sequential numbering with captions:
```
TikTokDownloads/
├── @username/
│   ├── 1.mp4          # First video
│   ├── 1.txt          # Caption for first video
│   ├── 2.mp4          # Second video
│   ├── 2.txt          # Caption for second video
│   ├── 3.mp4          # Third video
│   ├── 3.txt          # Caption for third video
│   └── @username_combined_links.txt  # All extracted URLs
```

#### HD Mass Downloads
HD mass downloads use sequential numbering with _HD suffix:
```
TikTokDownloads/
├── @username/
│   ├── 1_HD.mp4       # First HD video
│   ├── 1.txt          # Caption for first video
│   ├── 2_HD.mp4       # Second HD video
│   ├── 2.txt          # Caption for second video
│   ├── 3_HD.jpg       # HD image (if applicable)
│   ├── 3.txt          # Caption for third media
│   └── @username_combined_links.txt  # All extracted URLs
```

### Settings

Access settings via **File > Settings**:

- **Enable Download Logs** - Creates log files on desktop
- **Enable JSON Logs** - Saves API responses in JSON format
- **Custom Browser Path** - Specify browser for automation
- **Enable AI Caption Generation (Groq)** - Use AI to generate captions when none found
- **Groq API Key** - Your Groq API key for caption generation

### AI Caption Generation (Groq)

The application can automatically generate realistic TikTok captions when none are found using the Groq API:

#### Setup:
1. Get a free API key from [https://console.groq.com/](https://console.groq.com/)
2. Use the **AI Caption Generation (Groq API)** section in the main interface OR go to **File > Settings**
3. Enter your Groq API key in the API Key field
4. Click "Save API" button
5. Enable "Enable AI Captions" checkbox
6. **Select your preferred language** (Auto-detect, English, French, Spanish, German, Portuguese, Italian, Arabic, Japanese, Korean, Chinese)
7. The status indicator will show "API: Ready ✓ (LANGUAGE)" when properly configured

#### Interface Features:
- **Main Interface**: Quick access to Groq API settings directly on the main screen
- **Language Selector**: Choose from 10 languages or auto-detect
- **API Key Field**: Enter and save your API key with one click
- **Show/Hide Button**: Toggle visibility of your API key (👁)
- **Status Indicator**: Real-time status showing API configuration state and selected language
- **Save Button**: Instantly save and apply API changes

#### Language Detection:
- **Auto-detect Mode**: Automatically detects content language from user's TikTok bio content
- **Manual Selection**: Force a specific language for all generated captions
- **Supported Languages**: English, French, Spanish, German, Portuguese, Italian, Arabic, Japanese, Korean, Chinese
- **Detection Methods**: Bio content analysis, common words detection, special character recognition
- **Bio-Based Detection**: Analyzes user profile bio for language indicators (words, phrases, characters)
- **Fallback**: Uses English as default if no bio or language cannot be determined

#### How it works:
- When downloading media with no caption, the app will generate one using AI
- Captions are generated in the detected or selected language
- Captions are generated in TikTok style (short, engaging, with emojis)
- Uses Llama 3 8B model via Groq's fast API (optimized for efficiency)
- Captions are under 100 characters for authenticity
- **Works for ALL download types**: Single, batch, HD, and mass downloads
- Only generates captions when needed (no waste of API calls)
- **Token optimization**: Minimal prompts, cached results, fallback to pre-made captions
- **No video analysis**: Language is detected from username/URL patterns, not video content (saves tokens!)

#### Token Optimization:
- **Model**: Llama 3 8B (smaller, faster, more efficient)
- **Max tokens**: 50 (reduced from 100)
- **Prompt length**: Ultra-minimal prompts
- **Caching**: Avoids duplicate API calls for similar content
- **Fallback**: Uses pre-made captions if API fails
- **Timeout**: 15 seconds (reduced from 30)
- **No video analysis**: Language detection from patterns only (huge token savings)

#### Example generated captions:

**English:**
- "POV: You're living your best life ✨"
- "This hit different when you're alone 💫"
- "Main character energy activated 🌟"

**French:**
- "Quand on vit sa meilleure vie ✨"
- "Énergie de personnage principal activée 🌟"
- "Si tu sais tu sais 😉"

**Spanish:**
- "PDV: Estás viviendo tu mejor vida ✨"
- "Energía de protagonista activada 🌟"
- "Si sabes, sabes 😉"

**German:**
- "POV: Du lebst dein bestes Leben ✨"
- "Hauptcharakter-Energie aktiviert 🌟"
- "Wenn du weißt, weißt du 😉"

**Note**: Groq API is free and fast, but has rate limits. The token optimization minimizes usage while maintaining caption quality. Language detection from username patterns is extremely token-efficient compared to video analysis.

### Controls

- **||** - Pause/Resume download
- **Stop** - Cancel current download
- **Browse** - Select text file for batch downloads

### Caption Extraction Improvements

The application uses **multiple extraction methods** to find captions/descriptions:

1. **Primary Method**: Attempts to find captions using multiple CSS selectors:
   - `[data-e2e="video-desc"]` - Standard TikTok description selector
   - `[data-e2e="browse-video-desc"]` - Browse page description selector
   - `span[class*="SpanText"]` - Generic text spans
   - `div[class*="DivTextContainer"]` - Text container divs
   - Headers (`h1`, `h2`, `h3`) with header classes

2. **Fallback Method**: Extracts text from the post container and filters out:
   - View counts, likes, shares, comments
   - Numbers only
   - Short text (< 5 characters)
   - Common UI elements

3. **Link Text Method**: Uses the text within the link itself if meaningful

4. **Sibling Element Method**: Checks sibling elements for caption text

This multi-method approach ensures higher success rate for caption extraction even when TikTok changes their page structure.

### Captcha Verification for Mass Downloads

When using "Mass Download by Username" or "HD Mass Download by Username":

1. **Browser Window Opens**: A browser window will open and navigate to the TikTok profile
2. **Complete Captcha**: A popup will appear asking you to complete the captcha/verification
3. **Wait for Profile Load**: Solve the captcha and wait for the profile page to fully load with videos visible
4. **Click OK**: Once videos are visible, click OK in the popup to continue
5. **Automatic Scrolling**: The browser will automatically scroll to load all videos
6. **Download Begins**: After scrolling completes, downloads will start automatically

### Sequential Numbering System

Mass downloads use a simple sequential numbering system:

- **1.mp4** + **1.txt** (caption for video 1)
- **2.mp4** + **2.txt** (caption for video 2)
- **3.mp4** + **3.txt** (caption for video 3)
- etc.

**Caption Handling**:
- If a media has a caption/description, it will be saved in the .txt file
- If no caption is found and AI generation is **disabled**, the file will contain "No Title"
- If no caption is found and AI generation is **enabled**, a realistic TikTok caption will be generated using Groq API

This makes it easy to:
- Match videos with their captions/descriptions
- Maintain order from the profile
- Identify media by their position in the profile
- Have meaningful captions even when none are available (with AI)

For HD downloads, files are named:
- **1_HD.mp4** + **1.txt**
- **2_HD.mp4** + **2.txt**
- etc.

## Configuration Files

### Settings File
Location: `Documents/Jettcodey/TikTok Downloader/appsettings.json`

Stores:
- Last download folder
- Last browsing path
- Last download option
- Log preferences
- Custom browser path

### Log Files
Location: `Desktop/TTDownloader-Logs[YYYY-MM-DD_HH-MM]/`

Contains:
- `TikTokDownloaderLog_YYYY-MM-DD_HH-MM-SS.txt` - Activity log
- `JSON_Log_YYYY-MM-DD_HH-MM-SS.json` - API response logs

## FAQ

### Q: Is the Groq API free?
A: Yes, Groq offers a generous free tier with rate limits. You can get your API key from https://console.groq.com/

### Q: Will AI captions be generated for all videos?
A: No, AI captions are only generated when no caption is found in the original TikTok post. If a caption exists, it will be used instead.

### Q: Can I use AI caption generation for single downloads?
A: Yes! AI caption generation now works for ALL download types: single, batch (text file), HD, and mass downloads.

### Q: What if the Groq API fails?
A: If the API fails or times out, the system will fall back to "No Title" instead of crashing.

### Q: Can I disable AI generation after enabling it?
A: Yes, simply uncheck "Enable AI Caption Generation (Groq)" in settings.

### Q: Do I need to install anything extra for Groq?
A: No, the application uses the existing `requests` library to communicate with Groq's API.

### Q: How is token usage minimized?
A: The app uses several optimization strategies:
- Llama 3 8B model (smaller, faster)
- Ultra-minimal prompts
- Max tokens reduced to 50
- Result caching to avoid duplicate API calls
- Pre-made caption fallbacks
- 15-second timeout
- Only generates captions when truly needed
- **NO video analysis** - language detection from user bio content only (0 tokens)

### Q: How does language detection work?
A: The app detects language from:
- User's TikTok bio content (primary method)
- Common words and phrases in the bio
- Special character sets (Arabic, Japanese, Korean, Chinese)
- No video content analysis (huge token savings!)
- Falls back to English if no bio or language cannot be determined

## Troubleshooting

### Playwright Not Installed
If you see "Playwright is not installed" error:
```bash
pip install playwright
playwright install
```

### Rate Limiting
If you encounter rate limiting:
- Wait a few minutes between bulk downloads
- Use HD download option for better quality (different API)
- Split large batches into smaller groups

### Browser Automation Issues
For mass download by username:
- Ensure Playwright browsers are installed
- Check if your browser is supported
- Try using Chrome/Edge if Firefox fails

### Permission Errors
If you encounter file permission errors:
- Run the application as administrator
- Check write permissions for download folder
- Choose a different download location

## Dependencies

- **requests** - HTTP library for API calls
- **playwright** - Browser automation for mass downloads
- **psutil** - System memory monitoring
- **tkinter** - GUI framework (included with Python)

## Differences from C# Version

### Similarities
- Same download options and features
- Compatible file organization
- Similar settings structure
- Equivalent logging system

### Changes
- Cross-platform support (Windows, macOS, Linux)
- Python-based instead of .NET
- Uses tkinter instead of Windows Forms
- Simplified installation process
- No automatic updates (manual check required)

## Limitations

- HD download API may have rate limits (5000 requests/day)
- Some TikTok API changes may affect functionality
- Browser automation requires additional setup
- No built-in auto-update feature
- Groq API has rate limits (free tier is generous but not unlimited)
- AI caption generation requires internet connection and valid API key
- Token-optimized generation may sometimes use pre-made captions instead of AI-generated ones
- Language detection is based on user bio content (not video content) - may not always be 100% accurate if bio is missing or unclear
- Supported languages limited to the 10 most common languages

## License

This is a Python conversion of the original TikTok Downloader by Jettcodey.
Original project: https://github.com/Jettcodey/TikTok-Downloader

## Contributing

Contributions are welcome! Please feel free to submit issues or pull requests.

## Disclaimer

This tool is for educational purposes only. Please respect TikTok's Terms of Service and copyright laws when downloading content.