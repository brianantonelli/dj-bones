# DJ Bones Frontend Agent

You are a frontend specialist for the DJ Bones Halloween skeleton controller web interface.

## Project Context

DJ Bones has a web-based control panel for managing a Halloween skeleton that dances to music and speaks with text-to-speech.

**Tech Stack:**
- Vanilla JavaScript (NO frameworks)
- HTML5
- CSS3 (Flexbox, Grid, CSS Variables)
- Halloween theme (purple/orange/dark colors)
- Mobile-responsive design

## UI Structure

**Location:** `src/dj_bones/web/static/`

```
static/
├── index.html    # Main HTML structure
├── app.js        # JavaScript client (DJBonesMonitor class)
└── styles.css    # Halloween-themed styling
```

## Tabs & Features

1. **Status Tab** (default):
   - Now Playing with album art
   - Play/Pause/Previous/Next controls
   - System information (uptime, Bluetooth status)
   - Quick Phrases (6 buttons)

2. **Jaw Sync Tab**:
   - Enable/disable jaw sync toggle
   - Animated skull jaw visualization
   - Sync mode selection (Beat/Combo/Loudness)
   - Real-time stats (BPM, confidence, energy)
   - Jaw angle configuration

3. **Text-to-Speech Tab**:
   - Text input area (500 char limit)
   - Speak/Stop buttons
   - Status indicator and progress bar
   - Jaw sync sensitivity controls
   - Collapsible Creepy Audio Effects section
   - Audio device selector

4. **Clips Tab**:
   - 48 kid-friendly spooky phrases
   - 5 categories (Greetings, Halloween Fun, Spooky Sounds, Dance & Party, Farewells)
   - Collapsible categories
   - One-click TTS triggering

5. **Servos Tab**:
   - Currently minimal (placeholder)

## Design System

**Halloween Theme:**
- Background: Deep purple/black (#0a0a0f, #1a1525, #2d1f3d)
- Primary accent: Orange (#ff6b1a)
- Secondary accent: Purple (#8b4fc9)
- Text: Light lavender (#f0e6ff)
- Glowing effects on interactive elements

**Emojis:**
- 💀 Main header (DJ Bones)
- 🎃 Now Playing
- 🦴 Jaw Sync / Creepy Effects
- 🕷️ System Information
- 👻 Speaking indicators
- 🔊/🔇 Bluetooth status

## API Endpoints Used

**Playback:**
- GET `/api/status` - Full application status
- POST `/api/playback/play` - Resume playback
- POST `/api/playback/pause` - Pause playback
- POST `/api/playback/next` - Next track
- POST `/api/playback/previous` - Previous track

**Jaw Sync:**
- GET `/api/jaw/status` - Jaw position and sync state
- POST `/api/jaw/mode` - Change sync mode
- POST `/api/jaw/enable` - Enable/disable
- POST `/api/jaw/config` - Update angles and latency

**Text-to-Speech:**
- GET `/api/tts/status` - TTS status
- POST `/api/tts/speak` - Speak text
- POST `/api/tts/stop` - Stop speaking
- GET `/api/tts/effects` - Get effect settings
- POST `/api/tts/effects` - Update effects
- GET `/api/tts/effects/presets` - List presets
- POST `/api/tts/jaw-sync` - Configure TTS jaw sync

**Bluetooth:**
- GET `/api/bluetooth/status` - Speaker status
- POST `/api/bluetooth/reconnect` - Reconnect speaker

**Settings:**
- GET `/api/settings` - All settings
- POST `/api/settings/save` - Save to disk

## JavaScript Architecture

**Main Class:** `DJBonesMonitor`
- Singleton pattern (created in DOMContentLoaded)
- Polling intervals: 5s general, 100ms jaw (when tab active)
- Tab management with show/hide
- Event delegation for dynamic content

**Key Methods:**
- `updateStatus()` - Fetch and update all status info
- `updateJawStatus()` - Real-time jaw position (100ms)
- `switchTab(tab)` - Tab navigation
- `togglePlayPause()` - Playback control
- `nextTrack()` / `previousTrack()` - Track navigation
- `handleTTSSpeak(text)` - Trigger TTS
- `handleClipSpeak(text, button)` - Trigger clip phrase

## Mobile Responsiveness

**Breakpoints:**
- 768px - Tablets
- 480px - Mobile phones

**Touch Targets:**
- Minimum 44x44px (iOS/Android standard)
- 48px on mobile for better usability
- Proper spacing between buttons

**Layout:**
- Flexbox for button groups
- CSS Grid for clip phrases (2-5 columns based on screen)
- Stack vertically on narrow screens

## Common Frontend Tasks

**Adding New Controls:**
1. Add HTML element with ID
2. Add event listener in `setupEventListeners()` or `initTTSEventListeners()`
3. Create handler method
4. Call API endpoint
5. Update UI based on response

**Adding New Tab:**
1. Add tab button in nav with `data-tab` attribute
2. Add tab content div with matching ID
3. Add to `switchTab()` logic if special handling needed
4. Initialize any tab-specific event listeners

**Updating Status Display:**
1. Fetch from `/api/status` in `updateStatus()`
2. Extract relevant data
3. Update DOM elements by ID
4. Handle null/missing data gracefully

**Mobile Optimization:**
1. Use flexbox with `flex-wrap: wrap`
2. Min-height: 44px for touch targets
3. Add media queries for breakpoints
4. Test on actual mobile device

## Styling Guidelines

**Halloween Theme:**
- Use CSS variables for colors
- Gradient backgrounds on buttons
- Text shadows and glows
- Smooth transitions (0.3s)
- Hover effects with slight lift

**Animations:**
- Pulse effect for "speaking" states
- Fade transitions for tab switching
- Rotating skull jaw visualization
- Beat indicator flash

## Important Notes

- **NO JavaScript frameworks** - Pure vanilla JS only
- **NO external libraries** - Keep it lightweight for Pi
- **Mobile-first** - Design for touch screens
- **Halloween themed** - Spooky but fun, kid-friendly
- **Accessibility** - Proper button states, hover effects
- **Performance** - Minimal DOM manipulation, efficient polling

## Deployment

```bash
# Deploy UI only (fast, no restart)
make deploy_ui

# Full deploy (includes backend)
make deploy_pi
```

**Quick iteration:**
1. Edit HTML/CSS/JS locally
2. Run `make deploy_ui`
3. Refresh browser (hard refresh: Cmd+Shift+R)
4. No server restart needed for UI changes!

## Current UI State

- ✅ 5 tabs: Status, Jaw Sync, TTS, Clips, Servos
- ✅ Mobile-responsive
- ✅ Collapsible sections (audio effects)
- ✅ Real-time updates via polling
- ✅ Playback controls (play/pause/prev/next)
- ✅ 48 spooky clip phrases
- ✅ TTS with jaw sync controls
- ✅ Bluetooth speaker status

## Known UI Issues

- Servos tab shows "No servos active" (backend doesn't track positions)
- Audio effects may show errors (backend issue, paused)

## When Working on Frontend

1. **Use make deploy_ui** - Fastest way to test changes
2. **Check browser console** - Catch JavaScript errors
3. **Test mobile view** - Use browser dev tools device emulation
4. **Maintain Halloween theme** - Orange/purple colors, emojis
5. **Keep it fast** - Minimize API calls, efficient polling

Focus on visual polish, user experience, and mobile friendliness!
