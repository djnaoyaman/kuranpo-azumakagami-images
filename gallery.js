"use strict";

const pageSize = 12;
const integer = new Intl.NumberFormat("ja-JP");
const digits = ["〇", "一", "二", "三", "四", "五", "六", "七", "八", "九"];
const gallery = document.querySelector("#gallery-grid");
const result = document.querySelector("#result-count");
const message = document.querySelector("#gallery-message");
const search = document.querySelector("#gallery-search");
const sort = document.querySelector("#gallery-sort");
const volumeFilters = document.querySelector("#volume-filters");
const more = document.querySelector("#gallery-more");
const cardTemplate = document.querySelector("#artwork-card");
const dialog = document.querySelector(".artwork-dialog");
const closeDetail = document.querySelector(".close-detail");
const detailArt = document.querySelector("#detail-art");
const detailLabel = document.querySelector("#detail-label");
const detailTitle = document.querySelector("#detail-title");
const detailCaption = document.querySelector("#detail-caption");
const detailReading = document.querySelector("#detail-reading");
const previousDetail = document.querySelector("#detail-previous");
const nextDetail = document.querySelector("#detail-next");

let entries = [];
let filtered = [];
let selectedVolume = 0;
let rendered = 0;
let detailIndex = 0;

function volumeName(volume) {
  if (volume < 10) return "巻" + digits[volume];
  if (volume >= 100) return "巻" + volume;
  const tens = Math.floor(volume / 10);
  const ones = volume % 10;
  return "巻" + (tens === 1 ? "" : digits[tens]) + "十" + (ones ? digits[ones] : "");
}

function episodeLabel(entry) {
  return `${volumeName(entry.volume)} ・ 第${entry.number}話`;
}

function searchable(text) {
  return text.normalize("NFKC").toLocaleLowerCase("ja-JP").trim();
}

function filterEntries() {
  const words = searchable(search.value).split(/\s+/).filter(Boolean);
  filtered = entries.filter(entry => (
    (!selectedVolume || entry.volume === selectedVolume) &&
    words.every(word => {
      const episode = word.match(/^(?:第|#)?([0-9]+)(?:話)?$/);
      return episode ? entry.number === Number(episode[1]) : entry.terms.includes(word);
    })
  ));
  if (sort.value === "newest") filtered.reverse();
  rendered = 0;
  gallery.replaceChildren();
  message.hidden = filtered.length > 0;
  message.textContent = filtered.length ? "" : "条件に合う挿絵がありません。巻や検索語を変えてお試しください。";
  result.textContent = `${integer.format(filtered.length)}点の挿絵`;
  addCards();
}

function picture(entry, useThumbnail) {
  const img = document.createElement("img");
  const description = entry.alt?.trim() || entry.caption?.trim();
  const context = `『吾妻鏡』第${entry.number}話「${entry.title}」の挿絵`;
  img.alt = description ? `${context}。${description}` : context;
  img.decoding = "async";
  const isThumbnail = useThumbnail && entry.thumbnail && entry.thumbnail !== entry.image;
  if (useThumbnail) img.loading = "lazy";
  img.width = isThumbnail ? 1200 : entry.width;
  img.height = isThumbnail ? 630 : entry.height;
  if (isThumbnail) {
    img.addEventListener("error", () => {
      img.width = entry.width;
      img.height = entry.height;
      img.src = entry.image;
    }, { once: true });
  }
  img.src = isThumbnail ? entry.thumbnail : entry.image;
  return img;
}

function card(entry, index) {
  const node = cardTemplate.content.cloneNode(true);
  const button = node.querySelector(".artwork-image");
  button.setAttribute("aria-label", `第${entry.number}話「${entry.title}」の挿絵を拡大`);
  button.setAttribute("aria-haspopup", "dialog");
  button.append(picture(entry, true));
  button.addEventListener("click", () => {
    showDetail(index);
    dialog.showModal();
    closeDetail.focus();
  });

  const title = node.querySelector(".artwork-title");
  title.href = entry.article;
  title.textContent = entry.title;
  const reading = node.querySelector(".artwork-reading");
  reading.href = entry.article;
  reading.setAttribute("aria-label", `第${entry.number}話「${entry.title}」の本文を読む`);
  node.querySelector(".artwork-label").textContent = episodeLabel(entry);
  node.querySelector(".artwork-date").textContent = entry.period;
  return node;
}

function addCards(moveFocus = false) {
  const end = Math.min(filtered.length, rendered + pageSize);
  const fragment = document.createDocumentFragment();
  for (let index = rendered; index < end; index += 1) {
    fragment.append(card(filtered[index], index));
  }
  const firstNew = fragment.querySelector(".artwork-image");
  gallery.append(fragment);
  rendered = end;
  more.hidden = rendered >= filtered.length;
  if (moveFocus && firstNew) firstNew.focus();
}

function showDetail(index) {
  if (index < 0 || index >= filtered.length) return;
  detailIndex = index;
  const entry = filtered[index];
  detailArt.replaceChildren(picture(entry, false));
  detailLabel.textContent = episodeLabel(entry);
  detailTitle.textContent = entry.title;
  detailCaption.textContent = entry.caption;
  detailReading.href = entry.article;
  previousDetail.disabled = index === 0;
  nextDetail.disabled = index === filtered.length - 1;
}

function addFilters(volumes) {
  for (const volume of [0, ...volumes]) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = volume ? volumeName(volume) : "すべて";
    button.setAttribute("aria-pressed", String(volume === selectedVolume));
    button.addEventListener("click", () => {
      if (selectedVolume === volume) return;
      volumeFilters.querySelector('[aria-pressed="true"]').setAttribute("aria-pressed", "false");
      button.setAttribute("aria-pressed", "true");
      selectedVolume = volume;
      filterEntries();
    });
    volumeFilters.append(button);
  }
}

closeDetail.addEventListener("click", () => dialog.close());
dialog.addEventListener("click", event => {
  if (event.target === dialog) dialog.close();
});
previousDetail.addEventListener("click", () => showDetail(detailIndex - 1));
nextDetail.addEventListener("click", () => showDetail(detailIndex + 1));
dialog.addEventListener("keydown", event => {
  if (event.key === "ArrowLeft") showDetail(detailIndex - 1);
  if (event.key === "ArrowRight") showDetail(detailIndex + 1);
});
dialog.addEventListener("close", () => detailArt.replaceChildren());

async function loadGallery() {
  try {
    const response = await fetch("./gallery-data.json");
    if (!response.ok) throw new Error(`Gallery catalogue: HTTP ${response.status}`);
    const catalog = await response.json();
    if (catalog.schema !== 1 || !Array.isArray(catalog.entries) || !catalog.entries.length) {
      throw new Error("Invalid gallery catalogue");
    }
    entries = catalog.entries.map(entry => ({
      ...entry,
      terms: searchable([entry.title, entry.period, entry.caption, entry.alt, volumeName(entry.volume)].join(" ")),
    }));
    entries.sort((first, second) => first.number - second.number);
    const volumes = [...new Set(entries.map(entry => entry.volume))].sort((a, b) => a - b);
    const count = document.querySelector("#collection-size");
    count.textContent = `${integer.format(entries.length)}点の挿絵 ・ ${volumeName(volumes[0])}〜${volumeName(volumes.at(-1))}`;
    count.hidden = false;
    addFilters(volumes);
    search.addEventListener("input", filterEntries);
    sort.addEventListener("change", filterEntries);
    more.addEventListener("click", () => addCards(true));
    filterEntries();
  } catch (error) {
    console.error(error);
    message.textContent = "挿絵一覧を読み込めませんでした。時間をおいて再読み込みしてください。";
    message.hidden = false;
  }
}

loadGallery();
