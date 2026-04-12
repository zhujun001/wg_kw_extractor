const API_BASE = '/wargame/api';

async function fetchJson(url, options = {}) {
  const res = await fetch(url, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...options.headers,
    },
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.error || `HTTP ${res.status}`);
  }
  return data;
}

export async function createGame(battlefield, redMode, blueMode) {
  return fetchJson(`${API_BASE}/create/`, {
    method: 'POST',
    body: JSON.stringify({ battlefield, red_mode: redMode, blue_mode: blueMode }),
  });
}

export async function getPhase(gameId) {
  return fetchJson(`${API_BASE}/${gameId}/phase/`, { cache: 'no-store' });
}

export async function getPlayerView(gameId, side) {
  return fetchJson(`${API_BASE}/${gameId}/player_view/?side=${side}`, { cache: 'no-store' });
}

export async function getRefereeView(gameId) {
  return fetchJson(`${API_BASE}/${gameId}/referee_view/`, { cache: 'no-store' });
}

export async function submitOrders(gameId, side, orders) {
  return fetchJson(`${API_BASE}/${gameId}/submit_orders/`, {
    method: 'POST',
    body: JSON.stringify({ side, orders }),
  });
}

export async function endRound(gameId, side) {
  return fetchJson(`${API_BASE}/${gameId}/end_round/`, {
    method: 'POST',
    body: JSON.stringify({ side }),
  });
}

export async function runAiRed(gameId) {
  return fetchJson(`${API_BASE}/${gameId}/run_ai_red/`, { method: 'POST' });
}

export async function runAiBlue(gameId) {
  return fetchJson(`${API_BASE}/${gameId}/run_ai_blue/`, { method: 'POST' });
}

export async function resolveRound(gameId) {
  return fetchJson(`${API_BASE}/${gameId}/resolve_round/`, { method: 'POST' });
}

export async function listGames() {
  const data = await fetchJson(`${API_BASE}/list_games/`);
  return data.games || [];
}

export async function loadGame(gameId) {
  return fetchJson(`${API_BASE}/load_game/`, {
    method: 'POST',
    body: JSON.stringify({ game_id: gameId }),
  });
}

export async function deleteGame(gameId) {
  return fetchJson(`${API_BASE}/delete_game/`, {
    method: 'POST',
    body: JSON.stringify({ game_id: gameId }),
  });
}

export async function renameGame(gameId, name) {
  return fetchJson(`${API_BASE}/update_game_name/`, {
    method: 'POST',
    body: JSON.stringify({ game_id: gameId, name }),
  });
}

export async function listBattlefields() {
  const data = await fetchJson(`${API_BASE}/battlefields/`);
  return data.battlefields || [];
}

export async function saveBattlefield(name, battlefield) {
  return fetchJson(`${API_BASE}/battlefields/save/`, {
    method: 'POST',
    body: JSON.stringify({ name, battlefield }),
  });
}

export async function getBattlefield(battlefieldId) {
  return fetchJson(`${API_BASE}/battlefields/${battlefieldId}/`);
}

export async function deleteBattlefield(battlefieldId) {
  return fetchJson(`${API_BASE}/battlefields/delete/`, {
    method: 'POST',
    body: JSON.stringify({ battlefield_id: battlefieldId }),
  });
}
