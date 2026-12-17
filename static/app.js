const state = {
  algorithm: 'iterative',
  inputSize: 6,
  dataset: 'FIFA23_official_data.csv',
  playersPool: [],
  samples: [],
  sampleIndex: 0,
  benchmarks: [],
  chart: null,
};

function showError(message) {
  const banner = document.getElementById('errorBanner');
  const text = document.getElementById('errorBannerText');
  text.textContent = message;
  banner.classList.remove('d-none');
  banner.classList.add('d-flex');
}

function clearError() {
  const banner = document.getElementById('errorBanner');
  banner.classList.add('d-none');
  banner.classList.remove('d-flex');
}

const factorial = (n) => {
  let res = 1;
  for (let i = 2; i <= n; i++) res *= i;
  return res;
};

const formatMs = (val) => {
  if (val === null || val === undefined || val < 0) return '—';
  if (val < 0.01) return '< 0,01 ms';
  return `${val.toLocaleString('id-ID', { minimumFractionDigits: 2, maximumFractionDigits: 2 })} ms`;
};

function escapeHtml(text) {
  const div = document.createElement('div');
  div.textContent = String(text ?? '');
  return div.innerHTML;
}

function renderPitch(players) {
  const grid = document.getElementById('lineupGrid');
  grid.innerHTML = players
    .map(
      (player) => `
      <div class="player-card">
        <div class="avatar">
          <span>${escapeHtml(player.shortName)}</span>
          <b>${escapeHtml(player.rating)}</b>
        </div>
        <div class="min-w-0">
          <p class="player-name" title="${escapeHtml(player.name)}">${escapeHtml(player.name)}</p>
          <span class="player-pos" title="${escapeHtml(player.position)} · ${escapeHtml(player.club)}">${escapeHtml(player.position)} · ${escapeHtml(player.club)}</span>
        </div>
      </div>`
    )
    .join('');
}

function renderPlayersTable(players) {
  const tbody = document.getElementById('playersTableBody');
  tbody.innerHTML = players
    .map(
      (p, idx) => `
      <tr>
        <td class="fw-bold text-secondary">${idx + 1}</td>
        <td class="fw-bold" style="color: #263328;">${escapeHtml(p.name)}</td>
        <td><span class="badge rounded-pill" style="background: #d1cac1; color: #263328;">${escapeHtml(p.position)}</span></td>
        <td><span class="badge rounded-pill" style="background: #263328; color: #efebd9;">${escapeHtml(p.rating)}</span></td>
        <td>${escapeHtml(p.club)}</td>
        <td>${escapeHtml(p.nationality)}</td>
      </tr>`
    )
    .join('');
}

function renderBenchmarkTable(rows) {
  const tbody = document.getElementById('benchmarkTableBody');
  const displayRows = rows.length
    ? rows
    : [5, 6, 7, 8].map((size) => ({
        size,
        possibilities: factorial(size),
        iterative_ms: -1,
        recursive_ms: -1,
      }));

  tbody.innerHTML = displayRows
    .map(
      (row) => `
      <tr class="${row.size === state.inputSize ? 'table-active' : ''}">
        <td class="fw-bolder" style="color: #263328;">${row.size} pemain</td>
        <td>${row.possibilities.toLocaleString('id-ID')}</td>
        <td>${formatMs(row.iterative_ms)}</td>
        <td>${formatMs(row.recursive_ms)}</td>
      </tr>`
    )
    .join('');
}

function renderChart(rows) {
  const overlay = document.getElementById('chartEmptyOverlay');
  const ctx = document.getElementById('benchmarkChart').getContext('2d');

  if (!rows.length) {
    overlay.classList.remove('d-none');
    if (state.chart) {
      state.chart.destroy();
      state.chart = null;
    }
    return;
  }

  overlay.classList.add('d-none');
  const labels = rows.map((r) => `n = ${r.size}`);
  const iterData = rows.map((r) => r.iterative_ms);
  const recData = rows.map((r) => r.recursive_ms);

  if (state.chart) {
    state.chart.destroy();
    state.chart = null;
  }

  state.chart = new Chart(ctx, {
    type: 'bar',
    data: {
      labels,
      datasets: [
        {
          label: 'Iteratif (ms)',
          data: iterData,
          backgroundColor: '#6d8c75',
          borderRadius: 6,
          barPercentage: 0.65,
        },
        {
          label: 'Rekursif (ms)',
          data: recData,
          backgroundColor: '#263328',
          borderRadius: 6,
          barPercentage: 0.65,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            label: (context) => `${context.dataset.label}: ${formatMs(context.parsed.y)}`,
          },
        },
      },
      scales: {
        x: {
          grid: { display: false },
          ticks: { font: { family: 'DM Sans', weight: '700', size: 11 }, color: '#263328' },
        },
        y: {
          beginAtZero: true,
          grid: { color: '#e2dccf' },
          ticks: {
            font: { family: 'DM Sans', size: 10 },
            color: '#5f7261',
            callback: (value) => `${value} ms`,
          },
        },
      },
    },
  });
}

function updateConfigUI() {
  document.getElementById('possibilitiesValue').textContent = factorial(state.inputSize).toLocaleString('id-ID');
  document.querySelectorAll('.algo-btn').forEach((btn) => {
    btn.classList.toggle('active', btn.dataset.algo === state.algorithm);
  });
  document.querySelectorAll('.size-button').forEach((btn) => {
    btn.classList.toggle('active', Number(btn.dataset.size) === state.inputSize);
  });

  const activePlayers = state.playersPool.slice(0, state.inputSize);
  renderPitch(activePlayers);
  renderPlayersTable(activePlayers);
  renderBenchmarkTable(state.benchmarks);
}

function updateSamplePager() {
  const pager = document.getElementById('samplePager');
  const label = document.getElementById('sampleIndexLabel');
  if (!state.samples.length) {
    pager.classList.add('d-none');
    return;
  }
  pager.classList.remove('d-none');
  label.textContent = `#${state.sampleIndex + 1} / ${state.samples.length}`;
  renderPitch(state.samples[state.sampleIndex]);
}

async function loadDatasetsAndPlayers(datasetName) {
  clearError();
  try {
    const playersRes = await fetch(`/api/players?dataset=${encodeURIComponent(datasetName || '')}&limit=12`);
    if (!playersRes.ok) throw new Error(`HTTP ${playersRes.status}`);
    const playersJson = await playersRes.json();
    state.dataset = playersJson.dataset;
    state.playersPool = playersJson.players || [];
    state.samples = [];
    state.sampleIndex = 0;
    document.getElementById('runTimeBadge').classList.add('d-none');
    document.getElementById('datasetCountBadge').textContent =
      `Top ${state.inputSize} dari ${(playersJson.total_in_dataset || 0).toLocaleString('id-ID')} pemain`;
    updateConfigUI();
    updateSamplePager();
  } catch (err) {
    showError('Gagal memuat data pemain dari server: ' + err.message);
  }
}

async function init() {
  try {
    const dsRes = await fetch('/api/datasets');
    if (!dsRes.ok) throw new Error(`HTTP ${dsRes.status}`);
    const dsJson = await dsRes.json();
    const select = document.getElementById('datasetSelect');
    if (dsJson.datasets && dsJson.datasets.length) {
      select.innerHTML = dsJson.datasets
        .map((name) => `<option value="${escapeHtml(name)}">${escapeHtml(name)}</option>`)
        .join('');
      state.dataset = dsJson.default || dsJson.datasets[0];
      select.value = state.dataset;
    }
    await loadDatasetsAndPlayers(state.dataset);
    renderBenchmarkTable([]);
    renderChart([]);
  } catch (err) {
    showError('Gagal terhubung ke server Python: ' + err.message);
  }
}

document.querySelectorAll('.algo-btn').forEach((btn) => {
  btn.addEventListener('click', () => {
    state.algorithm = btn.dataset.algo;
    updateConfigUI();
  });
});

document.querySelectorAll('.size-button').forEach((btn) => {
  btn.addEventListener('click', () => {
    state.inputSize = Number(btn.dataset.size);
    state.samples = [];
    state.sampleIndex = 0;
    document.getElementById('runTimeBadge').classList.add('d-none');
    updateSamplePager();
    updateConfigUI();
  });
});

document.getElementById('datasetSelect').addEventListener('change', async (e) => {
  await loadDatasetsAndPlayers(e.target.value);
});

document.getElementById('prevSampleBtn').addEventListener('click', () => {
  if (!state.samples.length) return;
  state.sampleIndex = (state.sampleIndex - 1 + state.samples.length) % state.samples.length;
  updateSamplePager();
});

document.getElementById('nextSampleBtn').addEventListener('click', () => {
  if (!state.samples.length) return;
  state.sampleIndex = (state.sampleIndex + 1) % state.samples.length;
  updateSamplePager();
});

document.getElementById('errorBannerClose').addEventListener('click', clearError);

document.getElementById('runAnalysisBtn').addEventListener('click', async () => {
  clearError();
  const btn = document.getElementById('runAnalysisBtn');
  const label = document.getElementById('runBtnLabel');
  btn.disabled = true;
  label.textContent = 'Memproses...';

  try {
    const res = await fetch('/api/analyze', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        algorithm: state.algorithm,
        input_size: state.inputSize,
        dataset: state.dataset,
      }),
    });
    const data = await res.json();
    if (!res.ok) {
      showError(data.error || 'Terjadi kesalahan saat menganalisis.');
      return;
    }

    state.samples = data.samples || [];
    state.sampleIndex = state.samples.length > 1 ? 1 : 0;
    state.benchmarks = data.benchmarks || [];

    const badge = document.getElementById('runTimeBadge');
    badge.textContent = formatMs(data.run_time_ms);
    badge.classList.remove('d-none');

    updateSamplePager();
    renderBenchmarkTable(state.benchmarks);
    renderChart(state.benchmarks);
    renderPlayersTable(data.selected_players || []);
  } catch (err) {
    showError('Gagal menghubungi server Python: ' + err.message);
  } finally {
    btn.disabled = false;
    label.textContent = 'Jalankan Analisis';
  }
});

init();
