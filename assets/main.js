// Shared front-end entry point. Templates load this file from /static/js/main.js.
document.addEventListener('DOMContentLoaded', () => {
  // Do not autoplay: browsers require a deliberate user action for audio playback.
  document.querySelectorAll('audio[data-site-music]').forEach((player) => {
    player.addEventListener('error', () => {
      const note = player.parentElement?.querySelector('[data-music-fallback]');
      if (note) note.hidden = false;
    });
  });
});
