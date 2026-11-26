# Then…

# PHASE 3:
# Smart Filtering Pack

# Then…

# PHASE 4:
# Map Intelligence Pack (heatmap, clustering, routing — minus nearest rare finder)

# Then…

# PHASE 5:
# Compass Mode + Proximity Alerts (with toggle buttons)


import subprocess
import json
import re
import os
import datetime
import time
import requests
from flask import Flask, jsonify, render_template_string
from dotenv import load_dotenv
import pytz

local_tz = pytz.timezone("America/Los_Angeles")

load_dotenv()
app = Flask(__name__)
channel_id = "348769770671308800"
user_token = os.getenv("DISCORD_TOKEN")
assets_dir = "static/assets"
os.makedirs(assets_dir, exist_ok=True)

# Master spawn list
active_spawns = []

# Backend Caching variables to prevent Discord 1015 IP Bans
LAST_DISCORD_FETCH = 0
FETCH_COOLDOWN = 30  # Wait at least 30 seconds before pinging Discord again

# =======================
# Apple Maps Pro Pack UI
# =======================
HTML_TEMPLATE = r"""<!DOCTYPE html>
<html>
<head>
  <title>Live Pokémon Map</title>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0">

  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />

  <style>
    html, body {
      height: 100%;
      margin: 0;
      padding: 0;
      font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
      background: #000;
      overflow: hidden;
    }

    #map {
      height: 100vh;
      width: 100vw;
    }

    /* Light / Dark glass toggle */
    .mode-toggle {
      position: fixed;
      top: 12px;
      right: 12px;
      z-index: 9999;
      padding: 6px 12px;
      border-radius: 999px;
      font-size: 13px;
      font-weight: 500;
      background: rgba(30, 30, 30, 0.55);
      color: #f5f5f7;
      backdrop-filter: blur(18px);
      border: 1px solid rgba(255, 255, 255, 0.18);
      cursor: pointer;
      user-select: none;
      transition: 0.2s ease;
    }
    .mode-toggle span { opacity: 0.6; }
    .mode-toggle .mode-active { opacity: 1; }

    /* Compass */
    .compass-btn {
      position: fixed;
      top: 58px;
      right: 12px;
      z-index: 9999;
      width: 38px;
      height: 38px;
      background: rgba(30,30,30,0.45);
      backdrop-filter: blur(18px);
      border-radius: 10px;
      border: 1px solid rgba(255,255,255,0.18);
      display: flex;
      align-items: center;
      justify-content: center;
      cursor: pointer;
      color: white;
      font-size: 18px;
    }

    /* Recenter */
    .recenter-btn {
      position: fixed;
      top: 104px;
      right: 12px;
      z-index: 9999;
      width: 38px;
      height: 38px;
      background: rgba(30,30,30,0.45);
      backdrop-filter: blur(18px);
      border-radius: 10px;
      border: 1px solid rgba(255,255,255,0.18);
      display: flex;
      align-items: center;
      justify-content: center;
      cursor: pointer;
      color: white;
      font-size: 20px;
    }

    /* Location status toast */
    .loc-status {
      display: none;
      position: fixed;
      bottom: 16px;
      left: 50%;
      transform: translateX(-50%);
      z-index: 9999;
      max-width: calc(100vw - 32px);
      padding: 8px 14px;
      border-radius: 12px;
      font-size: 13px;
      background: rgba(30,30,30,0.8);
      color: #fff;
      backdrop-filter: blur(18px);
      text-align: center;
    }

    /* Pulsing location dot */
    .pulse-dot {
      width: 16px;
      height: 16px;
      background: #007aff;
      border-radius: 50%;
      box-shadow: 0 0 12px rgba(0,122,255,0.9);
      animation: pulse 2s infinite;
      border: 2px solid white;
    }
    @keyframes pulse {
      0% { transform: scale(1); opacity: 0.9; }
      50% { transform: scale(1.25); opacity: 0.6; }
      100% { transform: scale(1); opacity: 0.9; }
    }

    /* Countdown bubble */
    .countdown-bubble {
      font-size: 12px;
      font-weight: 600;
      padding: 3px 6px;
      border-radius: 6px;
      background: rgba(0,0,0,0.85);
      color: #fff;
      box-shadow: 0 2px 6px rgba(0,0,0,0.35);
      text-align: center;
      min-width: 32px;
    }

    /* ========== Liquid Glass Bottom Sheet ========== */

    #sheetBackdrop {
      position: fixed;
      inset: 0;
      background: rgba(0,0,0,0.28);
      opacity: 0;
      pointer-events: none;
      transition: opacity 0.25s ease;
      z-index: 9998;
    }
    #sheetBackdrop.visible {
      opacity: 1;
      pointer-events: auto;
    }

    #infoSheet {
      position: fixed;
      left: 0;
      right: 0;
      bottom: 0;
      margin: 0 auto;
      max-width: 640px;
      transform: translateY(100%);
      opacity: 0;
      transition: transform 0.28s cubic-bezier(0.22, 0.61, 0.36, 1), opacity 0.25s ease;
      z-index: 9999;
      padding: 12px 16px 20px;
      border-radius: 24px 24px 0 0;
      background:
        linear-gradient(135deg, rgba(255,255,255,0.92), rgba(245,245,247,0.88));
      backdrop-filter: blur(40px) saturate(1.4);
      box-shadow:
        0 -18px 45px rgba(0,0,0,0.55),
        inset 0 1px 0 rgba(255,255,255,0.8);
      border: 1px solid rgba(255,255,255,0.7);
    }
    #infoSheet.open {
      transform: translateY(0);
      opacity: 1;
    }

    .sheet-handle {
      width: 40px;
      height: 4px;
      border-radius: 999px;
      margin: 4px auto 10px;
      background: linear-gradient(to right, rgba(255,255,255,0.9), rgba(255,255,255,0.65));
      box-shadow: 0 1px 0 rgba(255,255,255,0.9);
    }

    .sheet-header {
      display: flex;
      align-items: center;
      gap: 12px;
      margin-bottom: 8px;
    }
    .sheet-icon-wrap {
      width: 44px;
      height: 44px;
      border-radius: 18px;
      display: flex;
      align-items: center;
      justify-content: center;
      background: radial-gradient(circle at 30% 10%, rgba(255,255,255,0.85), rgba(255,255,255,0.1));
      box-shadow:
        0 4px 10px rgba(0,0,0,0.25),
        inset 0 0 0 0.5px rgba(255,255,255,0.9);
    }
    #sheetIcon {
      width: 38px;
      height: 38px;
      object-fit: contain;
    }
    .sheet-title-block {
      display: flex;
      flex-direction: column;
      gap: 2px;
    }
    #sheetName {
      font-size: 18px;
      font-weight: 600;
      letter-spacing: -0.01em;
      color: #111;
    }
    #sheetMeta {
      font-size: 13px;
      color: #666;
    }

    .sheet-section {
      margin-top: 10px;
      padding-top: 8px;
      border-top: 1px solid rgba(0,0,0,0.06);
      display: flex;
      flex-direction: column;
      gap: 6px;
    }

    .sheet-row {
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 14px;
      color: #333;
    }
    .sheet-label {
      color: #555;
    }
    .sheet-value {
      font-weight: 500;
    }

    #sheetCountdown {
      font-variant-numeric: tabular-nums;
    }

    .sheet-actions {
      margin-top: 12px;
      display: flex;
      gap: 8px;
    }
    #sheetRouteBtn {
      flex: 1;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      padding: 10px 14px;
      border-radius: 999px;
      border: none;
      outline: none;
      background: linear-gradient(135deg, #0a84ff, #4facff);
      color: #fff;
      font-size: 15px;
      font-weight: 600;
      text-decoration: none;
      box-shadow: 0 6px 16px rgba(10,132,255,0.45);
    }

    /* ========== FILTER PANEL (Smart Filtering Pack) ========== */
    #filterPanel {
      position: fixed;
      top: 60px;
      left: 12px;
      width: 260px;
      max-width: 75vw;
      z-index: 9999;
      padding: 10px 12px 12px;
      border-radius: 18px;
      background: radial-gradient(circle at 0% 0%, rgba(255,255,255,0.9), rgba(240,242,247,0.85));
      backdrop-filter: blur(24px);
      box-shadow:
        0 10px 25px rgba(0,0,0,0.4),
        inset 0 0 0 0.5px rgba(255,255,255,0.9);
      border: 1px solid rgba(255,255,255,0.85);
      transition: transform 0.25s ease, opacity 0.25s ease;
      transform: scale(0.9);
      opacity: 0;
      pointer-events: none;
    }

    /* When open */
    #filterPanel.open {
      transform: scale(1);
      opacity: 1;
      pointer-events: auto;
    }

    /* FILTERS BUTTON */
    .filters-toggle-btn {
      position: fixed;
      top: 12px;
      left: 12px;
      z-index: 9999;
      padding: 8px 14px;
      border-radius: 12px;
      background: rgba(30,30,30,0.55);
      color: #fff;
      font-size: 14px;
      font-weight: 600;
      backdrop-filter: blur(18px);
      border: 1px solid rgba(255,255,255,0.2);
      cursor: pointer;
      user-select: none;
      transition: 0.2s;
    }
    .filters-toggle-btn:active {
      transform: scale(0.96);
    }

    .filter-header-row {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 6px;
    }
    .filter-title {
      font-size: 14px;
      font-weight: 600;
      color: #111;
    }
    .filter-clear-btn {
      border: none;
      background: transparent;
      color: #0a84ff;
      font-size: 12px;
      font-weight: 500;
      cursor: pointer;
      padding: 2px 4px;
    }

    .filter-group {
      margin-top: 6px;
    }

    .filter-label {
      font-size: 12px;
      font-weight: 500;
      color: #555;
      margin-bottom: 4px;
      display: block;
    }

    .filter-input {
      width: 100%;
      padding: 5px 8px;
      font-size: 12px;
      border-radius: 10px;
      border: 1px solid rgba(0,0,0,0.08);
      outline: none;
      background: rgba(255,255,255,0.9);
    }

    .chip-row {
      display: flex;
      flex-wrap: wrap;
      gap: 4px;
      margin-top: 4px;
    }
    .chip {
      border: none;
      border-radius: 999px;
      padding: 4px 8px;
      font-size: 11px;
      background: rgba(255,255,255,0.9);
      color: #333;
      cursor: pointer;
      box-shadow: 0 1px 2px rgba(0,0,0,0.1);
    }
    .chip-active {
      background: #0a84ff;
      color: #fff;
      box-shadow: 0 2px 6px rgba(10,132,255,0.5);
    }

    .toggle-row {
      display: flex;
      align-items: center;
      gap: 6px;
      font-size: 12px;
      color: #333;
      margin-top: 4px;
    }
    .toggle-row input[type="checkbox"] {
      accent-color: #0a84ff;
    }
  </style>
</head>

<body>

<div id="map"></div>

<div class="mode-toggle" id="modeToggle">
  <span id="lightLabel" class="mode-active">Light</span> / <span id="darkLabel">Dark</span>
</div>

<div id="locStatus" class="loc-status"></div>

<div class="compass-btn" id="compassBtn">🧭</div>
<div class="recenter-btn" id="recenterBtn">⌖</div>

<div id="filtersToggleBtn" class="filters-toggle-btn">Filters ⚙️</div>

<div id="filterPanel">
  <div class="filter-header-row">
    <span class="filter-title">Filters</span>
    <button id="clearFiltersBtn" class="filter-clear-btn">Reset</button>
  </div>

  <div class="filter-group">
    <label class="filter-label" for="speciesSearch">Species</label>
    <input id="speciesSearch" class="filter-input" type="text" placeholder="Search Pokémon">
    <div id="speciesChips" class="chip-row"></div>
  </div>

  <div class="filter-group">
    <label class="filter-label">Distance</label>
    <div id="distanceChips" class="chip-row">
      <button class="chip chip-active" data-distance="any">Any</button>
      <button class="chip" data-distance="500">≤ 500 m</button>
      <button class="chip" data-distance="1000">≤ 1 km</button>
      <button class="chip" data-distance="3000">≤ 3 km</button>
    </div>
  </div>

  <div class="filter-group">
    <label class="filter-label">Map clutter</label>
    <label class="toggle-row">
      <input type="checkbox" id="toggleIcons" checked>
      <span>Show Pokémon icons</span>
    </label>
    <label class="toggle-row">
      <input type="checkbox" id="toggleCountdowns" checked>
      <span>Show countdown badges</span>
    </label>
  </div>
</div>

<div id="sheetBackdrop"></div>
<div id="infoSheet">
  <div class="sheet-handle"></div>
  <div class="sheet-header">
    <div class="sheet-icon-wrap">
      <img id="sheetIcon" src="" alt="Pokémon">
    </div>
    <div class="sheet-title-block">
      <div id="sheetName">Pokémon</div>
      <div id="sheetMeta"></div>
    </div>
  </div>

  <div class="sheet-section">
    <div class="sheet-row">
      <span class="sheet-label">Expires in</span>
      <span id="sheetCountdown" class="sheet-value">--:--</span>
    </div>
    <div class="sheet-row">
      <span class="sheet-label">Distance</span>
      <span id="sheetDistance" class="sheet-value">–</span>
    </div>
  </div>

  <div class="sheet-actions">
    <a id="sheetRouteBtn" href="#" target="_blank">Open in Apple Maps</a>
  </div>
</div>

{% raw %}
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script>
/* ---------------- MAP ---------------- */
let map = L.map('map', {
  zoomControl: false,
  inertia: true,
  inertiaDeceleration: 3000,
  inertiaMaxSpeed: 1500,
}).setView([37.32, -121.88], 14);

L.control.zoom({ position: 'bottomright' }).addTo(map);

/* ---------------- TILES ----------------
   CARTO basemaps now require an API key (unauthenticated requests get an
   "API KEY REQUIRED" placeholder tile), so use Esri's keyless Canvas tiles.
   Native tiles stop at z16; Leaflet upscales beyond that. */
const ESRI_CANVAS = "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/";
const ESRI_ATTRIB = 'Tiles &copy; <a href="https://www.esri.com/">Esri</a> &mdash; Esri, HERE, Garmin, &copy; OpenStreetMap contributors';
function esriCanvas(style) {
  const opts = { maxZoom: 20, maxNativeZoom: 16 };
  return L.layerGroup([
    L.tileLayer(ESRI_CANVAS + "World_" + style + "_Gray_Base/MapServer/tile/{z}/{y}/{x}",
      Object.assign({ attribution: ESRI_ATTRIB }, opts)),
    L.tileLayer(ESRI_CANVAS + "World_" + style + "_Gray_Reference/MapServer/tile/{z}/{y}/{x}", opts)
  ]);
}
const lightLayer = esriCanvas("Light");
const darkLayer = esriCanvas("Dark");

let isDark = false;
lightLayer.addTo(map);

/* ---------------- USER LOCATION ---------------- */
const pulseIcon = L.divIcon({
  className: "",
  html: "<div class='pulse-dot'></div>",
  iconSize: [20, 20],
  iconAnchor: [10, 10]
});

let userMarker = null;
let lastUserLat = null;
let lastUserLon = null;

/* ---------------- FILTER STATE ---------------- */
let lastSpawns = [];
let markers = [];
let countdownData = [];
let selectedSpawn = null; // for bottom sheet countdown

let filterState = {
  species: [],            // array of names
  distance: "any",        // "any" or numeric string
  showIcons: true,
  showCountdowns: true
};

const FILTER_STORAGE_KEY = "pokeFiltersV1";

/* ---------------- DOM REFS (Filters + Sheet) ---------------- */
const speciesSearchInput = document.getElementById("speciesSearch");
const speciesChipsEl = document.getElementById("speciesChips");
const distanceChipsEl = document.getElementById("distanceChips");
const toggleIconsEl = document.getElementById("toggleIcons");
const toggleCountdownsEl = document.getElementById("toggleCountdowns");
const clearFiltersBtn = document.getElementById("clearFiltersBtn");

const filterPanel = document.getElementById("filterPanel");
const filtersToggleBtn = document.getElementById("filtersToggleBtn");

const sheet = document.getElementById("infoSheet");
const sheetBackdrop = document.getElementById("sheetBackdrop");
const sheetName = document.getElementById("sheetName");
const sheetMeta = document.getElementById("sheetMeta");
const sheetIcon = document.getElementById("sheetIcon");
const sheetCountdownEl = document.getElementById("sheetCountdown");
const sheetDistanceEl = document.getElementById("sheetDistance");
const sheetRouteBtn = document.getElementById("sheetRouteBtn");

/* ---------------- UTIL: Load/save filter state ---------------- */
function loadFilterState() {
  try {
    const saved = localStorage.getItem(FILTER_STORAGE_KEY);
    if (!saved) return;
    const parsed = JSON.parse(saved);
    if (parsed && typeof parsed === "object") {
      if (Array.isArray(parsed.species)) filterState.species = parsed.species;
      if (parsed.distance) filterState.distance = parsed.distance;
      if (typeof parsed.showIcons === "boolean") filterState.showIcons = parsed.showIcons;
      if (typeof parsed.showCountdowns === "boolean") filterState.showCountdowns = parsed.showCountdowns;
    }
  } catch (e) {
    console.warn("Failed to load filter state:", e);
  }
}

function saveFilterState() {
  try {
    localStorage.setItem(FILTER_STORAGE_KEY, JSON.stringify(filterState));
  } catch (e) {
    console.warn("Failed to save filter state:", e);
  }
}

/* ---------------- COUNTDOWN + DIST UTILS ---------------- */
function formatCountdown(ms) {
  let sec = Math.floor(ms / 1000);
  let m = Math.floor(sec / 60);
  let s = sec % 60;
  return m + ":" + String(s).padStart(2, "0");
}

function computeDistanceMeters(lat1, lon1, lat2, lon2) {
  const R = 6371000;
  const toRad = x => x * Math.PI / 180;
  const dLat = toRad(lat2 - lat1);
  const dLon = toRad(lon2 - lon1);
  const a =
    Math.sin(dLat / 2) * Math.sin(dLat / 2) +
    Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) *
    Math.sin(dLon / 2) * Math.sin(dLon / 2);
  const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
  return R * c;
}

/* ---------------- BOTTOM SHEET CONTROL ---------------- */
function openSheet(spawn) {
  selectedSpawn = spawn;

  sheetName.textContent = spawn.name;
  sheetIcon.src = spawn.icon || "";
  sheetCountdownEl.textContent = formatCountdown(spawn.expireTime - Date.now());

  sheetMeta.textContent = "Wild spawn";

  if (lastUserLat != null && lastUserLon != null) {
    const distM = computeDistanceMeters(lastUserLat, lastUserLon, spawn.lat, spawn.lon);
    if (distM < 1000) {
      sheetDistanceEl.textContent = Math.round(distM) + " m away";
    } else {
      sheetDistanceEl.textContent = (distM / 1000).toFixed(1) + " km away";
    }
  } else {
    sheetDistanceEl.textContent = "Unknown";
  }

  const mapsUrl =
    "https://maps.apple.com/?saddr=Current%20Location&daddr=" +
    encodeURIComponent(spawn.lat + "," + spawn.lon);
  sheetRouteBtn.href = mapsUrl;

  sheet.classList.add("open");
  sheetBackdrop.classList.add("visible");
}

function closeSheet() {
  selectedSpawn = null;
  sheet.classList.remove("open");
  sheetBackdrop.classList.remove("visible");
}

sheetBackdrop.addEventListener("click", closeSheet);

/* ---------------- FILTERS COLLAPSIBLE BUTTON ---------------- */
let filtersOpen = false;

filtersToggleBtn.addEventListener("click", () => {
  filtersOpen = !filtersOpen;
  if (filtersOpen) {
    filterPanel.classList.add("open");
    filtersToggleBtn.textContent = "Filters ❌";
  } else {
    filterPanel.classList.remove("open");
    filtersToggleBtn.textContent = "Filters ⚙️";
  }
});

/* ---------------- FILTER UI: species chips ---------------- */
function buildSpeciesChips() {
  if (!speciesChipsEl) return;
  speciesChipsEl.innerHTML = "";

  const term = (speciesSearchInput.value || "").trim().toLowerCase();
  const uniqueNames = Array.from(new Set(lastSpawns.map(s => s.name))).sort();

  uniqueNames.forEach(name => {
    if (term && !name.toLowerCase().includes(term)) return;

    const btn = document.createElement("button");
    btn.className = "chip";
    if (filterState.species.includes(name)) {
      btn.classList.add("chip-active");
    }
    btn.textContent = name;
    btn.dataset.name = name;
    btn.addEventListener("click", () => {
      const idx = filterState.species.indexOf(name);
      if (idx === -1) {
        filterState.species.push(name);
      } else {
        filterState.species.splice(idx, 1);
      }
      saveFilterState();
      buildSpeciesChips();
      renderSpawns();
    });
    speciesChipsEl.appendChild(btn);
  });
}

/* ---------------- FILTER UI: distance chips ---------------- */
function initDistanceChipsUI() {
  if (!distanceChipsEl) return;
  const buttons = distanceChipsEl.querySelectorAll(".chip");
  buttons.forEach(btn => {
    const val = btn.getAttribute("data-distance") || "any";
    if (val === filterState.distance) {
      btn.classList.add("chip-active");
    } else {
      btn.classList.remove("chip-active");
    }
    btn.addEventListener("click", () => {
      filterState.distance = val;
      saveFilterState();
      buttons.forEach(b => b.classList.remove("chip-active"));
      btn.classList.add("chip-active");
      renderSpawns();
    });
  });
}

/* ---------------- FILTER UI: toggles ---------------- */
function initToggleUI() {
  if (toggleIconsEl) {
    toggleIconsEl.checked = filterState.showIcons;
    toggleIconsEl.addEventListener("change", () => {
      filterState.showIcons = toggleIconsEl.checked;
      saveFilterState();
      renderSpawns();
    });
  }
  if (toggleCountdownsEl) {
    toggleCountdownsEl.checked = filterState.showCountdowns;
    toggleCountdownsEl.addEventListener("change", () => {
      filterState.showCountdowns = toggleCountdownsEl.checked;
      saveFilterState();
      renderSpawns();
    });
  }
}

/* ---------------- FILTER UI: search + reset ---------------- */
if (speciesSearchInput) {
  speciesSearchInput.addEventListener("input", () => {
    buildSpeciesChips();
  });
}

if (clearFiltersBtn) {
  clearFiltersBtn.addEventListener("click", () => {
    filterState = {
      species: [],
      distance: "any",
      showIcons: true,
      showCountdowns: true
    };
    saveFilterState();
    if (toggleIconsEl) toggleIconsEl.checked = true;
    if (toggleCountdownsEl) toggleCountdownsEl.checked = true;
    if (distanceChipsEl) {
      distanceChipsEl.querySelectorAll(".chip").forEach(btn => {
        const val = btn.getAttribute("data-distance") || "any";
        if (val === "any") btn.classList.add("chip-active");
        else btn.classList.remove("chip-active");
      });
    }
    buildSpeciesChips();
    renderSpawns();
  });
}

/* ---------------- RENDER SPAWNS USING FILTERS ---------------- */
function renderSpawns() {
  markers.forEach(m => map.removeLayer(m));
  markers = [];
  countdownData = [];

  const now = Date.now();
  const speciesSet = new Set(filterState.species || []);
  const distanceLimit =
    filterState.distance === "any" ? Infinity : parseFloat(filterState.distance);

  lastSpawns.forEach(spawn => {
    // species filter
    if (speciesSet.size > 0 && !speciesSet.has(spawn.name)) return;

    // distance filter
    if (distanceLimit !== Infinity && lastUserLat != null && lastUserLon != null) {
      const distM = computeDistanceMeters(lastUserLat, lastUserLon, spawn.lat, spawn.lon);
      if (distM > distanceLimit) return;
    }

    const expireTime = spawn.expireTime;

    // Pokémon icon marker
    let pokeMarker = null;
    if (filterState.showIcons) {
      const pokeIcon = L.icon({
        iconUrl: spawn.icon,
        iconSize: [48, 48],
        iconAnchor: [24, 24]
      });
      pokeMarker = L.marker([spawn.lat, spawn.lon], { icon: pokeIcon }).addTo(map);
      markers.push(pokeMarker);

      pokeMarker.on("click", () => {
        openSheet(spawn);
      });
    }

    // Countdown marker
    if (filterState.showCountdowns) {
      const initialStr = formatCountdown(expireTime - now);
      const countdownMarker = L.marker([spawn.lat, spawn.lon], {
        icon: L.divIcon({
          className: "",
          html: "<div class='countdown-bubble'>" + initialStr + "</div>",
          iconSize: [60, 30],
          iconAnchor: [30, 40]
        })
      }).addTo(map);
      markers.push(countdownMarker);
      countdownData.push({
        marker: countdownMarker,
        expires: expireTime
      });
    }
  });
}

/* ---------------- FETCH & CACHE SPAWNS (FRONTEND) ---------------- */
function fetchSpawns(userLat, userLon) {
  const cacheTime = localStorage.getItem('pokeCacheTime');
  const cacheData = localStorage.getItem('pokeCacheData');
  const now = Date.now();

  // If local browser cache exists and is less than 30 seconds old, use it!
  if (cacheTime && cacheData && (now - parseInt(cacheTime) < 30000)) {
    console.log("Using cached spawn data to save bandwidth");
    processSpawns(JSON.parse(cacheData));
    return;
  }

  // Otherwise, ask the backend
  console.log("Fetching fresh spawn data from backend");
  fetch("/data")
    .then(res => res.json())
    .then(spawns => {
      // Save to cache
      localStorage.setItem('pokeCacheData', JSON.stringify(spawns));
      localStorage.setItem('pokeCacheTime', Date.now());
      processSpawns(spawns);
    })
    .catch(err => console.error("Failed to fetch spawns:", err));
}

function processSpawns(spawns) {
  lastSpawns = spawns.map(spawn => ({
    name: spawn.name,
    lat: spawn.lat,
    lon: spawn.lon,
    icon: spawn.icon,
    expiresIso: spawn.expires,
    expireTime: new Date(spawn.expires).getTime()
  }));
  buildSpeciesChips();
  renderSpawns();
}

/* ---------------- USER LOCATION (watchPosition) ----------------
   Spawn fetching no longer waits on geolocation. Laptops have no GPS, so a
   high-accuracy fix can exceed a short timeout; we watch continuously with a
   generous timeout and fall back to low accuracy, surfacing errors on-screen. */
const locStatusEl = document.getElementById("locStatus");
let geoWatchId = null;
let usingHighAccuracy = true;

function showLocStatus(msg) {
  if (!locStatusEl) return;
  locStatusEl.textContent = msg || "";
  locStatusEl.style.display = msg ? "block" : "none";
}

function onPosition(pos) {
  lastUserLat = pos.coords.latitude;
  lastUserLon = pos.coords.longitude;
  showLocStatus("");
  if (!userMarker) {
    userMarker = L.marker([lastUserLat, lastUserLon], { icon: pulseIcon, zIndexOffset: 1000 }).addTo(map);
    map.setView([lastUserLat, lastUserLon], 14);
    renderSpawns(); // apply distance filter now that we know where the user is
  } else {
    userMarker.setLatLng([lastUserLat, lastUserLon]);
  }
}

function onPositionError(err) {
  console.warn("Geolocation error:", err.code, err.message);
  if (err.code === 1) {
    showLocStatus("Location blocked — allow it for this site (and for your browser in macOS Location Services).");
    return;
  }
  if (usingHighAccuracy) {
    usingHighAccuracy = false;  // retry with network-based location
    startLocationWatch();
    return;
  }
  if (!userMarker) showLocStatus("Locating… (" + (err.message || "position unavailable") + ")");
}

function startLocationWatch() {
  if (!navigator.geolocation) {
    showLocStatus("Location not supported by this browser.");
    return;
  }
  if (geoWatchId !== null) navigator.geolocation.clearWatch(geoWatchId);
  geoWatchId = navigator.geolocation.watchPosition(onPosition, onPositionError, {
    enableHighAccuracy: usingHighAccuracy,
    timeout: 20000,
    maximumAge: 30000
  });
}

/* ---------------- MAIN UPDATE LOOP ---------------- */
function updateMap() {
  fetchSpawns(lastUserLat, lastUserLon);
}

/* ---------------- INITIALIZE FILTER STATE & UI ---------------- */
loadFilterState();
initDistanceChipsUI();
initToggleUI();

/* Loop: Check geolocation and data every 10 seconds. 
   (The fetchSpawns function will block actual HTTP requests if cache is fresh) */
startLocationWatch();
updateMap();
setInterval(updateMap, 10000);

/* ---------------- LIVE COUNTDOWN REFRESH ---------------- */
setInterval(() => {
  const now = Date.now();

  countdownData.forEach(entry => {
    const msRemaining = entry.expires - now;
    if (!entry.marker._icon) return;

    if (msRemaining <= 0) {
      entry.marker._icon.innerHTML =
        "<div class='countdown-bubble'>Expired</div>";
      return;
    }

    entry.marker._icon.innerHTML =
      "<div class='countdown-bubble'>" + formatCountdown(msRemaining) + "</div>";
  });

  // Update sheet countdown too
  if (selectedSpawn && sheetCountdownEl) {
    const msRemaining = selectedSpawn.expireTime - now;
    if (msRemaining <= 0) {
      sheetCountdownEl.textContent = "Expired";
    } else {
      sheetCountdownEl.textContent = formatCountdown(msRemaining);
    }
  }
}, 1000);

/* ---------------- COMPASS ---------------- */
const compassBtn = document.getElementById("compassBtn");
if (window.DeviceOrientationEvent) {
  window.addEventListener("deviceorientation", e => {
    const heading = e.webkitCompassHeading || e.alpha;
    if (heading != null)
      compassBtn.style.transform = "rotate(" + heading + "deg)";
  });
}

/* ---------------- RECENTER ---------------- */
document.getElementById("recenterBtn").addEventListener("click", () => {
  if (userMarker)
    map.flyTo(userMarker.getLatLng(), 15);
});

/* ---------------- LIGHT/DARK MODE ---------------- */
const modeToggle = document.getElementById("modeToggle");
const lightLabel = document.getElementById("lightLabel");
const darkLabel = document.getElementById("darkLabel");

modeToggle.addEventListener("click", () => {
  if (isDark) {
    map.removeLayer(darkLayer);
    lightLayer.addTo(map);
    lightLabel.classList.add("mode-active");
    darkLabel.classList.remove("mode-active");
  } else {
    map.removeLayer(lightLayer);
    darkLayer.addTo(map);
    darkLabel.classList.add("mode-active");
    lightLabel.classList.remove("mode-active");
  }
  isDark = !isDark;
});
</script>
{% endraw %}

</body>
</html>
"""






# ============================
# Flask Routes + Discord Logic
# ============================

@app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE)

@app.route('/data')
def data():
    update_spawns()
    now = datetime.datetime.now(local_tz)
    valid = []

    for s in active_spawns:
        if s["expires"] > now:
            s_copy = s.copy()
            s_copy["expires"] = s_copy["expires"].isoformat()
            valid.append(s_copy)

    return jsonify(valid)


# =======================
# Discord Message Fetching
# =======================

def fetch_recent_messages():
    url = f"https://worker.adhrin.workers.dev/api/v9/channels/{channel_id}/messages?limit=100"
    
    auth_header = str(user_token) if user_token else ""
    headers = {
        "Authorization": auth_header
    }
    
    try:
        response = requests.get(url, headers=headers)
        response.raise_for_status() 
        return response.json()
    except requests.exceptions.RequestException as e:
        print(f"🚨 HTTP Error fetching Discord messages: {e}")
        return []
    except ValueError as e:
        print(f"🚨 JSON Decode Error: {e}")
        return []

def extract_data(message):
    try:
        embed = message["embeds"][0]
        title = embed.get("title", "")
        description = embed.get("description", "")

        name_match = re.match(r'100% ([A-Za-z\-]+)', title)
        if not name_match:
            return None

        name = name_match.group(1).lower()

        coord_match = (
            re.search(r'coordinate=([-+]?\d+\.\d+),([-+]?\d+\.\d+)', description)
            or re.search(r'q=([-+]?\d+\.\d+),([-+]?\d+\.\d+)', description)
        )
        if not coord_match:
            return None

        lat, lon = map(float, coord_match.groups())

        msg_timestamp = message.get("timestamp")
        if not msg_timestamp:
            return None

        msg_dt = datetime.datetime.fromisoformat(msg_timestamp).astimezone(local_tz)

        # Prefer the absolute "End: h:mm:ss AM/PM" time. The "(**26m 35s**)"
        # countdown is computed when the alert is generated, but Discord
        # delivery lags by up to ~30s, so timestamp + duration runs late.
        expire_dt = None
        time_match = re.search(r'End: (\d{1,2}:\d{2}:\d{2} [AP]M)', description)
        if time_match:
            end_t = datetime.datetime.strptime(time_match.group(1), "%I:%M:%S %p").time()
            expire_dt = local_tz.localize(datetime.datetime.combine(msg_dt.date(), end_t))
            # Handle spawns that cross midnight relative to the message time.
            if expire_dt - msg_dt < datetime.timedelta(hours=-12):
                expire_dt += datetime.timedelta(days=1)
            elif expire_dt - msg_dt > datetime.timedelta(hours=12):
                expire_dt -= datetime.timedelta(days=1)
        else:
            duration_match = re.search(r'\*\*(?:(\d+)m\s*)?(\d+)s\*\*', description)
            if not duration_match:
                return None
            mins = int(duration_match.group(1) or 0)
            secs = int(duration_match.group(2) or 0)
            expire_dt = msg_dt + datetime.timedelta(minutes=mins, seconds=secs)

        sprite_path = download_sprite(name)

        return {
            "name": name.title(),
            "lat": lat,
            "lon": lon,
            "expires": expire_dt,
            "expires_str": expire_dt.strftime("%a, %d %b %Y %I:%M:%S %p %Z"),
            "icon": sprite_path
        }

    except Exception as e:
        print(f"Parsing error: {e}")
        return None

def download_sprite(name):
    sprite_file = f"{assets_dir}/{name}.png"

    if os.path.exists(sprite_file):
        return f"/{sprite_file}"

    try:
        poke_api = f"https://pokeapi.co/api/v2/pokemon/{name}"
        poke_data = requests.get(poke_api).json()
        poke_id = poke_data["id"]

        sprite_url = (
            f"https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/other/official-artwork/{poke_id}.png"
        )

        img_data = requests.get(sprite_url).content
        with open(sprite_file, "wb") as f:
            f.write(img_data)

        return f"/{sprite_file}"

    except Exception:
        return "https://cdn-icons-png.flaticon.com/512/188/188987.png"


def update_spawns():
    global active_spawns, LAST_DISCORD_FETCH
    new_spawns = []
    
    current_time = time.time()

    # Only hit the Discord API if 30 seconds have passed
    if current_time - LAST_DISCORD_FETCH >= FETCH_COOLDOWN:
        messages = fetch_recent_messages()
        
        if messages:
            for msg in messages:
                parsed = extract_data(msg)
                if parsed:
                    # Avoid duplicates by coordinates
                    if all(
                        existing["lat"] != parsed["lat"] or existing["lon"] != parsed["lon"]
                        for existing in active_spawns
                    ):
                        new_spawns.append(parsed)
            
            # Update the cooldown timer
            LAST_DISCORD_FETCH = current_time

    # Always clean up expired spawns and add new ones
    now = datetime.datetime.now(local_tz)
    active_spawns = [s for s in active_spawns if s["expires"] > now] + new_spawns


if __name__ == '__main__':
    # Not 5000: macOS AirPlay Receiver owns *:5000, so https://localhost:5000
    # resolves to ::1 and hits AirPlay (ERR_SSL_PROTOCOL_ERROR).
    # Use "localhost" (not 127.0.0.1): the mkcert cert only covers localhost,
    # and geolocation needs a page without certificate errors.
    port = int(os.getenv("LOCAL_PORT", "5050"))
    print(f"🌍 Open https://localhost:{port} in your browser")
    app.run(host="localhost", port=port, ssl_context=('localhost.pem', 'localhost-key.pem'))