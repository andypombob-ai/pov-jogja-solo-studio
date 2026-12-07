/**
 * =========================================================================
 * POV JOGJA-SOLO — TIKTOK CONTENT MANAGER WEB APP (Google Apps Script)
 * Akun: @pov_jogja_solo
 * Folder Google Drive: Tiktok/ (ID: 1lOKFD7zTUkKimm4nXIpPrKqinhGUeMhV)
 * =========================================================================
 */

const FOLDER_ID = '1lOKFD7zTUkKimm4nXIpPrKqinhGUeMhV';
const ACCOUNT_HANDLE = '@pov_jogja_solo';
const STATUS_PROP_KEY = 'POV_EPISODE_STATUS_MAP_V1';

/**
 * Menampilkan halaman utama Web App
 */
function doGet() {
  return HtmlService.createHtmlOutputFromFile('Index')
    .setTitle('Dashboard Konten @pov_jogja_solo')
    .addMetaTag('viewport', 'width=device-width, initial-scale=1, maximum-scale=1')
    .setXFrameOptionsMode(HtmlService.XFrameOptionsMode.ALLOWALL);
}

/**
 * Mengambil seluruh daftar video (.mp4) dan caption (.txt) dari folder Google Drive Tiktok/
 */
function getEpisodesData() {
  const folder = DriveApp.getFolderById(FOLDER_ID);
  const files = folder.getFiles();

  const videos = {};
  const captions = {};

  while (files.hasNext()) {
    const f = files.next();
    const name = f.getName();
    if (name.endsWith('.mp4')) {
      const base = name.replace(/\.mp4$/i, '');
      videos[base] = {
        id: f.getId(),
        name: name,
        sizeMb: (f.getSize() / (1024 * 1024)).toFixed(2),
        updated: Utilities.formatDate(f.getLastUpdated(), 'Asia/Jakarta', 'dd MMM yyyy HH:mm'),
        downloadUrl: 'https://drive.google.com/uc?export=download&id=' + f.getId(),
        previewUrl: 'https://drive.google.com/file/d/' + f.getId() + '/view'
      };
    } else if (name.endsWith('_caption_tiktok.txt')) {
      const base = name.replace(/_caption_tiktok\.txt$/i, '');
      captions[base] = f.getBlob().getDataAsString('UTF-8');
    }
  }

  const statusMap = getStatusMap_();
  const keys = Object.keys(videos).sort();
  const list = keys.map(function(base, idx) {
    const v = videos[base];
    const parsed = parseCaptionText_(captions[base] || '');
    return {
      key: base,
      number: idx + 1,
      title: formatTitleFromKey_(base),
      fileName: v.name,
      sizeMb: v.sizeMb,
      updated: v.updated,
      downloadUrl: v.downloadUrl,
      previewUrl: v.previewUrl,
      schedule: parsed.schedule || '19:00 WIB',
      location: parsed.location || 'Yogyakarta / Jalan Jogja-Solo',
      caption: parsed.caption || '(Caption belum tersedia di folder Drive)',
      pinnedComment: parsed.pinnedComment || 'Kamu tim mana nih? Tulis di komentar ya, dab! 👇',
      status: statusMap[base] || 'belum' // 'belum' | 'jadwal' | 'tayang'
    };
  });

  return {
    account: ACCOUNT_HANDLE,
    folderUrl: 'https://drive.google.com/drive/folders/' + FOLDER_ID,
    triggerActive: isReminderTriggerActive_(),
    userEmail: Session.getEffectiveUser().getEmail(),
    episodes: list
  };
}

/**
 * Menyimpan status upload episode ('belum', 'jadwal', 'tayang')
 */
function updateEpisodeStatus(key, newStatus) {
  const allowed = ['belum', 'jadwal', 'tayang'];
  if (allowed.indexOf(newStatus) === -1) {
    throw new Error('Status tidak valid: ' + newStatus);
  }
  const map = getStatusMap_();
  map[key] = newStatus;
  PropertiesService.getUserProperties().setProperty(STATUS_PROP_KEY, JSON.stringify(map));
  return { ok: true, key: key, status: newStatus };
}

/**
 * Mengambil berita fakta terbaru seputar Jalan Jogja-Solo & Tol Jogja-Solo dari Google News RSS
 */
function getTrendingJogjaSoloNews() {
  const queries = [
    'Jalan Jogja Solo',
    'Tol Jogja Solo'
  ];
  const seen = {};
  const articles = [];

  queries.forEach(function(q) {
    const url = 'https://news.google.com/rss/search?q=' + encodeURIComponent(q) + '&hl=id&gl=ID&ceid=ID:id';
    try {
      const resp = UrlFetchApp.fetch(url, { muteHttpExceptions: true });
      if (resp.getResponseCode() !== 200) return;
      const xml = XmlService.parse(resp.getContentText());
      const items = xml.getRootElement().getChild('channel').getChildren('item');
      for (var i = 0; i < Math.min(items.length, 8); i++) {
        const it = items[i];
        const title = it.getChildText('title') || '';
        const link = it.getChildText('link') || '';
        const pubDateRaw = it.getChildText('pubDate') || '';
        const sourceEl = it.getChild('source');
        const source = sourceEl ? sourceEl.getText() : 'Berita Lokal';

        if (!title || seen[title]) continue;
        seen[title] = true;

        let formattedDate = pubDateRaw;
        try {
          formattedDate = Utilities.formatDate(new Date(pubDateRaw), 'Asia/Jakarta', 'dd MMM yyyy, HH:mm') + ' WIB';
        } catch (e) {}

        articles.push({
          title: title,
          link: link,
          source: source,
          pubDate: formattedDate,
          tag: q
        });
      }
    } catch (err) {
      // Lanjut ke query berikutnya bila gagal
    }
  });

  return articles.slice(0, 12);
}

/**
 * Mengaktifkan pengingat email otomatis setiap hari pukul 18.45 WIB
 */
function aktifkanPengingatHarian() {
  matikanPengingatHarian();
  ScriptApp.newTrigger('kirimPengingatHarian')
    .timeBased()
    .everyDays(1)
    .atHour(18)
    .nearMinute(45)
    .inTimezone('Asia/Jakarta')
    .create();
  return { active: true, message: 'Pengingat otomatis AKTIF setiap hari jam 18:45 WIB!' };
}

/**
 * Mematikan pengingat email harian
 */
function matikanPengingatHarian() {
  const triggers = ScriptApp.getProjectTriggers();
  triggers.forEach(function(tr) {
    if (tr.getHandlerFunction() === 'kirimPengingatHarian') {
      ScriptApp.deleteTrigger(tr);
    }
  });
  return { active: false, message: 'Pengingat otomatis dimatikan.' };
}

/**
 * Mengirim email pengingat harian untuk episode berikutnya yang belum tayang
 */
function kirimPengingatHarian() {
  const data = getEpisodesData();
  const nextEp = data.episodes.find(function(ep) { return ep.status === 'belum'; });
  const email = Session.getEffectiveUser().getEmail();
  if (!email) return { sent: false, message: 'Email tidak ditemukan.' };

  if (!nextEp) {
    MailApp.sendEmail({
      to: email,
      subject: '[POV Jogja-Solo] Semua Stok Video Sudah Terjadwal/Tayang! 🎉',
      body: 'Halo! Semua video di folder Google Drive Tiktok/ sudah berstatus Terjadwal atau Sudah Tayang.\n\n' +
            'Waktunya bikin stok episode minggu berikutnya!\n' +
            'Buka Folder Drive: ' + data.folderUrl
    });
    return { sent: true, message: 'Email pengingat stok habis terkirim ke ' + email };
  }

  const subject = '[POV Jogja-Solo] Saatnya Upload 19.00 WIB: ' + nextEp.title;
  const body =
    'Halo Tim ' + ACCOUNT_HANDLE + '!\n\n' +
    'Sebentar lagi jam prime time 19.00 WIB. Berikut video siap upload hari ini:\n\n' +
    '🎬 File Video: ' + nextEp.fileName + ' (' + nextEp.sizeMb + ' MB)\n' +
    '⬇️ Link Download Langsung: ' + nextEp.downloadUrl + '\n' +
    '🎵 Buka TikTok Studio: https://www.tiktok.com/tiktokstudio/upload\n' +
    '📍 Tag Lokasi: ' + nextEp.location + '\n\n' +
    '================ CAPTION SIAP COPY ================\n' +
    nextEp.caption + '\n\n' +
    '================ PINNED COMMENT ================\n' +
    nextEp.pinnedComment + '\n\n' +
    'Semangat konsisten 1 hari 1 video! 🚀';

  MailApp.sendEmail({ to: email, subject: subject, body: body });
  return { sent: true, message: 'Email tes berhasil dikirim ke ' + email + ' (' + nextEp.fileName + ')' };
}

/* ==================== HELPER INTERNAL ==================== */

function getStatusMap_() {
  const raw = PropertiesService.getUserProperties().getProperty(STATUS_PROP_KEY);
  if (!raw) return {};
  try { return JSON.parse(raw); } catch (e) { return {}; }
}

function isReminderTriggerActive_() {
  const triggers = ScriptApp.getProjectTriggers();
  return triggers.some(function(tr) {
    return tr.getHandlerFunction() === 'kirimPengingatHarian';
  });
}

function formatTitleFromKey_(key) {
  return key
    .replace(/^ep0?(\d+)_/i, 'Episode $1 — ')
    .replace(/_/g, ' ')
    .replace(/\b\w/g, function(c) { return c.toUpperCase(); });
}

function parseCaptionText_(raw) {
  if (!raw) return {};
  let schedule = '';
  let location = '';
  let pinnedComment = '';

  const schedMatch = raw.match(/Jadwal Upload Disarankan:\s*(.+)/i);
  if (schedMatch) schedule = schedMatch[1].trim();

  const locMatch = raw.match(/Tag Lokasi:\s*(.+)/i);
  if (locMatch) location = locMatch[1].trim();

  // Pisahkan bagian pinned comment atau rekomendasi bawah
  let mainPart = raw;
  const pinIdx = raw.indexOf('=== KOMENTAR PERTAMA UNTUK DI-PIN ===');
  const rekIdx = raw.indexOf('=== REKOMENDASI JAM UPLOAD');

  if (pinIdx !== -1) {
    mainPart = raw.substring(0, pinIdx);
    pinnedComment = raw.substring(pinIdx + '=== KOMENTAR PERTAMA UNTUK DI-PIN ==='.length).trim();
  } else if (rekIdx !== -1) {
    mainPart = raw.substring(0, rekIdx);
  }

  // Hapus header baris awal (=== CAPTION..., Jadwal..., Tag Lokasi...)
  const lines = mainPart.split('\n');
  const cleanLines = [];
  let started = false;
  for (var i = 0; i < lines.length; i++) {
    const ln = lines[i];
    if (!started) {
      if (ln.indexOf('===') === 0 || ln.indexOf('Jadwal Upload') === 0 || ln.indexOf('Tag Lokasi') === 0 || ln.trim() === '') {
        continue;
      }
      started = true;
    }
    cleanLines.push(ln);
  }

  return {
    schedule: schedule,
    location: location,
    caption: cleanLines.join('\n').trim(),
    pinnedComment: pinnedComment
  };
}
