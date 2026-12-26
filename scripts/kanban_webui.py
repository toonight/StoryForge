#!/usr/bin/env python3
"""
StoryForge Kanban Web UI

Serves an interactive Kanban board as a local web application.
Parses .kanban/ markdown files and renders a modern board view.

Usage:
    python kanban_webui.py [project_path] [--port PORT] [--no-browser]

Requires: Python 3.8+ (stdlib only, no pip dependencies)
"""

from __future__ import annotations

import argparse
import hashlib
import http.server
import json
import os
import sys
import urllib.request
import webbrowser
from pathlib import Path

sys.dont_write_bytecode = True  # no __pycache__ in the projects this is installed in

from kanban import (  # noqa: F401 (the parsers are part of this module's interface)
    load_board as parse_board,
    load_feature as parse_feature_file,
    load_story as parse_story_file,
    missing_features as find_missing_feature_files,
    missing_stories as find_missing_story_files,
)


# --- Configuration ---

DEFAULT_PORT = 8742
PORT_ATTEMPTS = 20
PROJECT_HEADER = "X-StoryForge-Project"


# --- HTML Template ---

HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>StoryForge Kanban Board</title>
<style>
  :root {
    --bg: #0d1117;
    --surface: #161b22;
    --surface2: #1c2129;
    --border: #30363d;
    --text: #e6edf3;
    --text-dim: #8b949e;
    --accent: #58a6ff;
    --green: #3fb950;
    --yellow: #d29922;
    --orange: #db6d28;
    --purple: #bc8cff;
    --red: #f85149;
    --pink: #f778ba;
  }

  * { margin: 0; padding: 0; box-sizing: border-box; }

  body {
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, sans-serif;
    background: var(--bg);
    color: var(--text);
    min-height: 100vh;
  }

  header {
    background: var(--surface);
    border-bottom: 1px solid var(--border);
    padding: 16px 24px;
    display: flex;
    align-items: center;
    justify-content: space-between;
  }

  header h1 {
    font-size: 20px;
    font-weight: 600;
    display: flex;
    align-items: center;
    gap: 10px;
  }

  header h1 .logo {
    width: 28px;
    height: 28px;
    background: linear-gradient(135deg, var(--accent), var(--purple));
    border-radius: 6px;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 16px;
  }

  .stats {
    display: flex;
    gap: 20px;
    font-size: 13px;
    color: var(--text-dim);
  }

  .stats .stat-value {
    color: var(--text);
    font-weight: 600;
  }

  .tabs {
    background: var(--surface);
    border-bottom: 1px solid var(--border);
    padding: 0 24px;
    display: flex;
    gap: 0;
  }

  .tab {
    padding: 10px 16px;
    font-size: 13px;
    color: var(--text-dim);
    cursor: pointer;
    border-bottom: 2px solid transparent;
    transition: all 0.2s;
  }

  .tab:hover { color: var(--text); }
  .tab.active {
    color: var(--text);
    border-bottom-color: var(--accent);
  }

  .board {
    display: none;
    gap: 16px;
    padding: 20px 24px;
    overflow-x: auto;
    min-height: calc(100vh - 110px);
    align-items: flex-start;
  }

  .column {
    min-width: 280px;
    max-width: 320px;
    flex: 1;
    background: var(--surface);
    border-radius: 10px;
    border: 1px solid var(--border);
    display: flex;
    flex-direction: column;
  }

  .column-header {
    padding: 14px 16px;
    border-bottom: 1px solid var(--border);
    display: flex;
    align-items: center;
    justify-content: space-between;
  }

  .column-title {
    font-size: 13px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.5px;
    display: flex;
    align-items: center;
    gap: 8px;
  }

  .column-title .dot {
    width: 10px;
    height: 10px;
    border-radius: 50%;
  }

  .col-backlog .dot { background: var(--text-dim); }
  .col-ready .dot { background: var(--yellow); }
  .col-inprogress .dot { background: var(--accent); }
  .col-review .dot { background: var(--orange); }
  .col-done .dot { background: var(--green); }

  .column-count {
    background: var(--surface2);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 1px 8px;
    font-size: 12px;
    color: var(--text-dim);
  }

  .column-cards {
    padding: 8px;
    display: flex;
    flex-direction: column;
    gap: 8px;
    overflow-y: auto;
    max-height: calc(100vh - 200px);
  }

  .card {
    background: var(--surface2);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 14px;
    cursor: pointer;
    transition: all 0.15s;
  }

  .card:hover {
    border-color: var(--accent);
    transform: translateY(-1px);
  }

  .card-id {
    font-size: 11px;
    color: var(--accent);
    font-weight: 600;
    margin-bottom: 6px;
  }

  .card-title {
    font-size: 13px;
    font-weight: 500;
    line-height: 1.4;
    margin-bottom: 10px;
  }

  .card-meta {
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-size: 11px;
    color: var(--text-dim);
  }

  .card-feature {
    background: var(--bg);
    border: 1px solid var(--border);
    border-radius: 4px;
    padding: 2px 6px;
    font-size: 10px;
  }

  .progress-bar {
    height: 4px;
    background: var(--border);
    border-radius: 2px;
    margin-top: 10px;
    overflow: hidden;
  }

  .progress-fill {
    height: 100%;
    background: var(--green);
    border-radius: 2px;
    transition: width 0.3s;
  }

  /* Features view */
  .features-view, .backlog-view {
    padding: 24px;
    display: none;
  }

  .features-view.active, .backlog-view.active, .board.active {
    display: flex;
  }

  .features-view.active, .backlog-view.active {
    display: block;
  }

  .feature-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
    gap: 12px;
    margin-top: 16px;
  }

  .feature-card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 18px;
  }

  .feature-card h3 {
    font-size: 14px;
    margin-bottom: 8px;
    display: flex;
    align-items: center;
    gap: 8px;
  }

  .feature-card .feat-id {
    color: var(--purple);
    font-size: 11px;
    font-weight: 600;
  }

  .feature-card .feat-status {
    font-size: 11px;
    padding: 2px 8px;
    border-radius: 10px;
    font-weight: 500;
  }

  .feat-status.done { background: rgba(63,185,80,0.15); color: var(--green); }
  .feat-status.inprogress { background: rgba(88,166,255,0.15); color: var(--accent); }

  .feature-stories {
    margin-top: 10px;
    font-size: 12px;
    color: var(--text-dim);
  }

  /* Backlog */
  .backlog-section {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 18px;
    margin-bottom: 12px;
  }

  .backlog-section h3 {
    font-size: 14px;
    margin-bottom: 10px;
    color: var(--yellow);
  }

  .backlog-section li {
    font-size: 13px;
    color: var(--text-dim);
    margin-left: 16px;
    margin-bottom: 4px;
  }

  /* Modal */
  .modal-overlay {
    display: none;
    position: fixed;
    top: 0; left: 0; right: 0; bottom: 0;
    background: rgba(0,0,0,0.6);
    z-index: 100;
    justify-content: center;
    align-items: center;
  }

  .modal-overlay.open {
    display: flex;
  }

  .modal {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 12px;
    width: 560px;
    max-height: 80vh;
    overflow-y: auto;
    padding: 24px;
  }

  .modal h2 {
    font-size: 16px;
    margin-bottom: 4px;
  }

  .modal .modal-id {
    color: var(--accent);
    font-size: 12px;
    font-weight: 600;
    margin-bottom: 16px;
  }

  .modal .modal-field {
    margin-bottom: 12px;
  }

  .modal .modal-label {
    font-size: 11px;
    color: var(--text-dim);
    text-transform: uppercase;
    letter-spacing: 0.5px;
    margin-bottom: 4px;
  }

  .modal .modal-value {
    font-size: 13px;
  }

  .modal .criteria-list {
    list-style: none;
    font-size: 13px;
  }

  .modal .criteria-list li {
    padding: 4px 0;
    display: flex;
    align-items: center;
    gap: 8px;
  }

  .modal .criteria-list .check {
    color: var(--green);
  }

  .modal .criteria-list .uncheck {
    color: var(--text-dim);
  }

  .close-btn {
    float: right;
    background: none;
    border: none;
    color: var(--text-dim);
    font-size: 20px;
    cursor: pointer;
  }

  .close-btn:hover { color: var(--text); }

  .empty-col {
    text-align: center;
    color: var(--text-dim);
    font-size: 12px;
    padding: 20px 10px;
    font-style: italic;
  }

  /* Warning banner */
  .warning-banner {
    background: rgba(210,153,34,0.12);
    border: 1px solid var(--yellow);
    border-radius: 8px;
    margin: 12px 24px 0;
    padding: 12px 16px;
    font-size: 13px;
    color: var(--yellow);
    display: none;
  }

  .warning-banner.visible { display: block; }

  .warning-banner strong { color: var(--text); }

  .warning-banner .missing-ids {
    margin-top: 4px;
    font-family: monospace;
    font-size: 12px;
    color: var(--text-dim);
  }

  /* Scrollbar */
  ::-webkit-scrollbar { width: 6px; height: 6px; }
  ::-webkit-scrollbar-track { background: transparent; }
  ::-webkit-scrollbar-thumb { background: var(--border); border-radius: 3px; }
  ::-webkit-scrollbar-thumb:hover { background: var(--text-dim); }
</style>
</head>
<body>

<header>
  <h1>
    <span class="logo">S</span>
    StoryForge Kanban
  </h1>
  <div class="stats">
    <span>Stories <span class="stat-value" id="total-stories">0</span></span>
    <span>Done <span class="stat-value" id="total-done">0</span></span>
    <span>Features <span class="stat-value" id="total-features">0</span></span>
    <span>Sprint <span class="stat-value" id="current-sprint">None</span></span>
  </div>
</header>

<div class="tabs">
  <div class="tab active" data-view="board">Board</div>
  <div class="tab" data-view="features">Features</div>
  <div class="tab" data-view="backlog">Backlog</div>
</div>

<div class="warning-banner" id="warning-banner"></div>

<div class="board active" id="board-view">
  <div class="column col-backlog">
    <div class="column-header">
      <span class="column-title"><span class="dot"></span> Backlog</span>
      <span class="column-count" id="count-backlog">0</span>
    </div>
    <div class="column-cards" id="cards-backlog"></div>
  </div>
  <div class="column col-ready">
    <div class="column-header">
      <span class="column-title"><span class="dot"></span> Ready</span>
      <span class="column-count" id="count-ready">0</span>
    </div>
    <div class="column-cards" id="cards-ready"></div>
  </div>
  <div class="column col-inprogress">
    <div class="column-header">
      <span class="column-title"><span class="dot"></span> In Progress</span>
      <span class="column-count" id="count-inprogress">0</span>
    </div>
    <div class="column-cards" id="cards-inprogress"></div>
  </div>
  <div class="column col-review">
    <div class="column-header">
      <span class="column-title"><span class="dot"></span> Review</span>
      <span class="column-count" id="count-review">0</span>
    </div>
    <div class="column-cards" id="cards-review"></div>
  </div>
  <div class="column col-done">
    <div class="column-header">
      <span class="column-title"><span class="dot"></span> Done</span>
      <span class="column-count" id="count-done">0</span>
    </div>
    <div class="column-cards" id="cards-done"></div>
  </div>
</div>

<div class="features-view" id="features-view"></div>
<div class="backlog-view" id="backlog-view"></div>

<div class="modal-overlay" id="modal-overlay">
  <div class="modal" id="modal"></div>
</div>

<script>
const DATA = __BOARD_DATA__;

// Escape HTML special characters to prevent XSS from markdown content
function esc(s) {
  const el = document.createElement('span');
  el.textContent = s;
  return el.innerHTML;
}

// --- Render Board ---
function statusToColumn(status) {
  const s = status.toLowerCase().replace(/\s+/g, '');
  const map = {
    'backlog': 'backlog',
    'ready': 'ready',
    'inprogress': 'inprogress',
    'review': 'review',
    'done': 'done',
  };
  return map[s] || 'backlog';
}

function renderCards() {
  const cols = { backlog: [], ready: [], inprogress: [], review: [], done: [] };

  DATA.stories.forEach(story => {
    const col = statusToColumn(story.status);
    cols[col].push(story);
  });

  Object.keys(cols).forEach(col => {
    const container = document.getElementById('cards-' + col);
    const count = document.getElementById('count-' + col);
    count.textContent = cols[col].length;

    if (cols[col].length === 0) {
      container.innerHTML = '<div class="empty-col">No stories</div>';
      return;
    }

    container.innerHTML = cols[col].map(story => {
      const pct = story.criteria_total > 0
        ? Math.round((story.criteria_done / story.criteria_total) * 100)
        : 0;
      const feat = story.feature.replace(/^(FEAT-\d+)\s*-?\s*/, '$1 ');
      return `
        <div class="card" onclick="openModal('${esc(story.id)}')">
          <div class="card-id">${esc(story.id)}</div>
          <div class="card-title">${esc(story.title)}</div>
          <div class="card-meta">
            <span class="card-feature">${esc(feat.split(' ')[0])}</span>
            <span>${story.criteria_done}/${story.criteria_total}</span>
          </div>
          ${story.criteria_total > 0 ? `
          <div class="progress-bar">
            <div class="progress-fill" style="width:${pct}%"></div>
          </div>` : ''}
        </div>`;
    }).join('');
  });

  // Stats
  document.getElementById('total-stories').textContent = DATA.stories.length;
  document.getElementById('total-done').textContent =
    DATA.stories.filter(s => s.status.toLowerCase() === 'done').length;
  document.getElementById('total-features').textContent = DATA.features.length;
  document.getElementById('current-sprint').textContent =
    DATA.sprint || 'None';
}

// --- Render Features ---
function renderFeatures() {
  const view = document.getElementById('features-view');

  // Build a lookup of feature files by ID
  const fileById = {};
  if (DATA.feature_files) {
    DATA.feature_files.forEach(ff => { fileById[ff.id] = ff; });
  }

  // Group features by initiative
  const byInit = {};
  DATA.initiatives.forEach(i => { byInit[i.id] = { ...i, features: [] }; });
  // Add an "unassigned" group for features not matching any initiative
  const unassigned = { id: '', title: 'Unassigned', status: '', features: [] };

  DATA.features.forEach(f => {
    const iid = f.initiative;
    if (byInit[iid]) {
      byInit[iid].features.push(f);
    } else {
      unassigned.features.push(f);
    }
  });

  let html = '';
  const groups = [...Object.values(byInit)];
  if (unassigned.features.length > 0) groups.push(unassigned);

  groups.forEach(init => {
    if (init.features.length === 0 && init.id) return;
    if (init.id) {
      html += `<h2 style="margin-bottom:4px;font-size:15px;">${esc(init.id)}: ${esc(init.title)}
        <span style="font-size:12px;color:var(--text-dim);font-weight:400;"> &mdash; ${esc(init.status)}</span></h2>`;
    }
    html += '<div class="feature-grid">';
    init.features.forEach(f => {
      const statusCls = f.status.toLowerCase().replace(/[^a-z]/g, '');
      const stories = DATA.stories.filter(s => (s.feature.match(/\bFEAT-\d+\b/g) || []).includes(f.id));
      const doneStories = stories.filter(s => s.status.toLowerCase() === 'done').length;
      const ff = fileById[f.id];
      const goal = ff && ff.goal ? ff.goal : '';
      html += `
        <div class="feature-card">
          <h3>
            <span class="feat-id">${esc(f.id)}</span>
            ${esc(f.title)}
            <span class="feat-status ${statusCls}">${esc(f.status)}</span>
          </h3>
          ${goal ? `<div style="font-size:12px;color:var(--text-dim);margin:6px 0;">${esc(goal)}</div>` : ''}
          <div class="feature-stories">
            <div style="font-size:11px;color:var(--text-dim);margin-bottom:4px;">
              Stories: ${doneStories}/${stories.length} done
            </div>
            ${stories.length > 0
              ? stories.map(s => {
                  const sIcon = s.status.toLowerCase() === 'done' ? '&#10003;' : '&#9675;';
                  const sColor = s.status.toLowerCase() === 'done' ? 'var(--green)' : 'var(--text-dim)';
                  return `<div><span style="color:${sColor}">${sIcon}</span> ${esc(s.id)}: ${esc(s.title)}</div>`;
                }).join('')
              : '<div style="font-style:italic">No tracked stories</div>'}
          </div>
          ${stories.length > 0 ? `
          <div class="progress-bar" style="margin-top:8px">
            <div class="progress-fill" style="width:${stories.length > 0 ? Math.round((doneStories / stories.length) * 100) : 0}%"></div>
          </div>` : ''}
        </div>`;
    });
    html += '</div>';
  });
  view.innerHTML = html;
}

// --- Render Backlog ---
function renderBacklog() {
  const view = document.getElementById('backlog-view');
  if (DATA.backlog_items.length === 0) {
    view.innerHTML = '<div class="empty-col" style="padding:40px">No backlog items</div>';
    return;
  }
  view.innerHTML = DATA.backlog_items.map(item => `
    <div class="backlog-section">
      <h3>${esc(item.title)}</h3>
      <ul>${item.details.map(d => `<li>${esc(d)}</li>`).join('')}</ul>
    </div>
  `).join('');
}

// --- Warning Banner ---
function renderWarnings() {
  const banner = document.getElementById('warning-banner');
  const msgs = (DATA.warnings || []).map(esc);

  if (msgs.length > 0) {
    banner.innerHTML = msgs.join('<br>');
    banner.classList.add('visible');
  } else {
    banner.classList.remove('visible');
  }
}

// --- Modal ---
function openModal(storyId) {
  const story = DATA.stories.find(s => s.id === storyId);
  if (!story) return;

  const modal = document.getElementById('modal');
  modal.innerHTML = `
    <button class="close-btn" onclick="closeModal()">&times;</button>
    <div class="modal-id">${esc(story.id)}</div>
    <h2>${esc(story.title)}</h2>
    <br>
    <div class="modal-field">
      <div class="modal-label">Status</div>
      <div class="modal-value">${esc(story.status)}</div>
    </div>
    <div class="modal-field">
      <div class="modal-label">Feature</div>
      <div class="modal-value">${esc(story.feature)}</div>
    </div>
    <div class="modal-field">
      <div class="modal-label">Initiative</div>
      <div class="modal-value">${esc(story.initiative)}</div>
    </div>
    <div class="modal-field">
      <div class="modal-label">Created</div>
      <div class="modal-value">${esc(story.created)}</div>
    </div>
    ${story.criteria.length > 0 ? `
    <div class="modal-field">
      <div class="modal-label">Acceptance Criteria (${story.criteria_done}/${story.criteria_total})</div>
      <ul class="criteria-list">
        ${story.criteria.map(c => `
          <li>
            <span class="${c.done ? 'check' : 'uncheck'}">${c.done ? '&#10003;' : '&#9675;'}</span>
            ${esc(c.text)}
          </li>
        `).join('')}
      </ul>
    </div>` : ''}
  `;
  document.getElementById('modal-overlay').classList.add('open');
}

function closeModal() {
  document.getElementById('modal-overlay').classList.remove('open');
}

document.getElementById('modal-overlay').addEventListener('click', e => {
  if (e.target.id === 'modal-overlay') closeModal();
});

document.addEventListener('keydown', e => {
  if (e.key === 'Escape') closeModal();
});

// --- Tabs ---
document.querySelectorAll('.tab').forEach(tab => {
  tab.addEventListener('click', () => {
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    tab.classList.add('active');
    const view = tab.dataset.view;
    document.getElementById('board-view').classList.toggle('active', view === 'board');
    document.getElementById('features-view').classList.toggle('active', view === 'features');
    document.getElementById('backlog-view').classList.toggle('active', view === 'backlog');
  });
});

// --- Live Reload ---
let _liveData = DATA;

async function pollForUpdates() {
  try {
    const resp = await fetch('/api/board');
    if (!resp.ok) return;
    const newData = await resp.json();
    const newJson = JSON.stringify(newData);
    const oldJson = JSON.stringify(_liveData);
    if (newJson !== oldJson) {
      _liveData = newData;
      // Update global DATA reference used by renderers
      Object.keys(newData).forEach(k => { DATA[k] = newData[k]; });
      renderCards();
      renderFeatures();
      renderBacklog();
      renderWarnings();
    }
  } catch (e) { /* ignore network errors */ }
}

setInterval(pollForUpdates, 3000);

// --- Init ---
renderCards();
renderFeatures();
renderBacklog();
renderWarnings();
</script>
</body>
</html>"""


# --- Server ---

def _project_key(kanban_dir: Path) -> str:
    """Identify a project without exposing its path."""
    return hashlib.sha256(str(kanban_dir.resolve()).encode("utf-8")).hexdigest()


def _embed_json(data: dict) -> str:
    """Serialize for a <script> block: no '<' means no tag can close it."""
    return json.dumps(data).replace("<", "\\u003c")


class KanbanServer(http.server.ThreadingHTTPServer):
    """Serves one project's board on localhost."""

    # On Windows, SO_REUSEADDR would let two servers share one port
    allow_reuse_address = os.name != "nt"

    def __init__(self, kanban_dir: Path, port: int):
        self.kanban_dir = kanban_dir
        self.project_key = _project_key(kanban_dir)
        super().__init__(("127.0.0.1", port), KanbanHandler)


class KanbanHandler(http.server.BaseHTTPRequestHandler):
    """HTTP handler that re-parses .kanban/ on every request for live updates."""

    server: KanbanServer

    def do_GET(self):
        # Otherwise a web page could read the board by pointing its own domain here (DNS rebinding)
        if self.headers.get("Host", "").rsplit(":", 1)[0].lower() not in ("127.0.0.1", "localhost"):
            self.send_response(403)
            self.end_headers()
            return
        if self.path in ("/", "/index.html"):
            page = HTML_TEMPLATE.replace("__BOARD_DATA__", _embed_json(parse_board(self.server.kanban_dir)))
            self._reply("text/html; charset=utf-8", page)
        elif self.path == "/api/board":
            self._reply("application/json", json.dumps(parse_board(self.server.kanban_dir), indent=2))
        else:
            self.send_response(404)
            self.end_headers()

    def _reply(self, content_type: str, body: str) -> None:
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-cache")
        self.send_header(PROJECT_HEADER, self.server.project_key)
        self.end_headers()
        self.wfile.write(body.encode("utf-8"))

    def log_message(self, format, *args):
        """Suppress default logging."""


def _is_same_project(url: str, kanban_dir: Path) -> bool:
    """Check whether the server at url already shows this project."""
    try:
        direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with direct.open(url + "/api/board", timeout=2) as response:
            return response.headers.get(PROJECT_HEADER) == _project_key(kanban_dir)
    except Exception:  # whatever answers on that port may not speak HTTP
        return False


def open_server(kanban_dir: Path, port: int, explicit: bool) -> tuple[KanbanServer | None, str]:
    """Return (server, url). The server is None if this project is already being served.

    A port used by another program is never taken over: the next free port is
    used, or OSError is raised if the port was requested explicitly.
    """
    last = port if explicit else port + PORT_ATTEMPTS
    while True:
        url = f"http://127.0.0.1:{port}"
        try:
            server = KanbanServer(kanban_dir, port)
            return server, f"http://127.0.0.1:{server.server_port}"
        except OSError:
            if _is_same_project(url, kanban_dir):
                return None, url
            if port >= last:
                raise
            port += 1


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="Serve the Kanban board as a local web page.")
    parser.add_argument("project", nargs="?", type=Path, default=Path.cwd())
    parser.add_argument("--port", type=int, help=f"default: {DEFAULT_PORT}, or the next free port")
    parser.add_argument("--no-browser", action="store_true", help="do not open a browser")
    args = parser.parse_args()

    kanban_dir = args.project / ".kanban"
    if not kanban_dir.is_dir():
        print(f"Error: No .kanban/ directory found in {args.project}")
        print("Run this from a StoryForge-managed project root.")
        sys.exit(1)

    port = DEFAULT_PORT if args.port is None else args.port
    try:
        server, url = open_server(kanban_dir, port, explicit=args.port is not None)
    except OSError as e:
        print(f"Error: Could not use port {port}: {e}")
        print("Another program is using it. Try --port <other_port>.")
        sys.exit(1)

    if server is None:
        print(f"This board is already open at: {url}")
    else:
        print(f"Kanban board available at: {url}")
        print("Press Ctrl+C to stop.")
    if not args.no_browser:
        webbrowser.open(url)
    if server is None:
        return

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
