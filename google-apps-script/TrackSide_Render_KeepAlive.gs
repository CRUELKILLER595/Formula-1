/**
 * TrackSide Render keep-alive for a Render FREE web service.
 * This sends GET /health every 10 minutes. It does not log into Render.
 * Do not install this trigger for a paid Render web service; paid services
 * do not spin down due to inactivity.
 */
const TRACKSIDE_RENDER_HEALTH_URL = 'https://YOUR-TRACKSIDE-API.onrender.com/health';
const TRACKSIDE_TRIGGER_HANDLER = 'pingTrackSideRenderHealth';

function installTrackSideKeepAlive() {
  if (!TRACKSIDE_RENDER_HEALTH_URL.startsWith('https://') || TRACKSIDE_RENDER_HEALTH_URL.includes('YOUR-TRACKSIDE')) {
    throw new Error('Edit TRACKSIDE_RENDER_HEALTH_URL and set your real Render /health URL first.');
  }

  // Remove any old duplicate triggers created by a previous installation.
  ScriptApp.getProjectTriggers().forEach((trigger) => {
    if (trigger.getHandlerFunction() === TRACKSIDE_TRIGGER_HANDLER) {
      ScriptApp.deleteTrigger(trigger);
    }
  });

  ScriptApp.newTrigger(TRACKSIDE_TRIGGER_HANDLER)
    .timeBased()
    .everyMinutes(10)
    .create();

  // Verify the URL now, not only when the scheduled trigger fires.
  pingTrackSideRenderHealth();
  Logger.log('TrackSide keep-alive trigger installed: every 10 minutes.');
}

function pingTrackSideRenderHealth() {
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(1000)) {
    Logger.log('Previous TrackSide health ping is still running; skipping this tick.');
    return;
  }

  try {
    const response = UrlFetchApp.fetch(TRACKSIDE_RENDER_HEALTH_URL, {
      method: 'get',
      followRedirects: true,
      muteHttpExceptions: true,
      headers: { 'Accept': 'application/json' }
    });
    const status = response.getResponseCode();
    Logger.log('TrackSide Render /health returned HTTP ' + status + ': ' + response.getContentText().slice(0, 300));
    if (status < 200 || status >= 300) {
      throw new Error('TrackSide health endpoint returned HTTP ' + status);
    }
  } finally {
    lock.releaseLock();
  }
}

function removeTrackSideKeepAlive() {
  ScriptApp.getProjectTriggers().forEach((trigger) => {
    if (trigger.getHandlerFunction() === TRACKSIDE_TRIGGER_HANDLER) {
      ScriptApp.deleteTrigger(trigger);
    }
  });
  Logger.log('TrackSide keep-alive trigger removed.');
}
