/* Loading, modals and flag submission stay in the stock CTFd ChallengeBoard. */
document.addEventListener('alpine:init', () => {
  // Coordinates share the 1440 × 650 board space. The turns are playable tiles.
  const rectangle = (w, h) => `M22 3Q${w / 2} -2 ${w - 22} 3Q${w - 3} 4 ${w - 3} 23L${w - 5} ${h - 22}Q${w - 6} ${h - 4} ${w - 25} ${h - 3}Q${w / 2} ${h + 1} 23 ${h - 4}Q3 ${h - 5} 3 ${h - 24}L6 25Q7 5 22 3Z`;
  const tiles = [
    { x: 110, y: 5, w: 190, h: 140 },
    { x: 295, y: 7, w: 185, h: 136 },
    { x: 475, y: 7, w: 188, h: 136 },
    { x: 655, y: 7, w: 183, h: 136 },
    { x: 828, y: 7, w: 158, h: 137 },
    { x: 978, y: 7, w: 220, h: 157, cx: '36%', cy: '43%', path: 'M22 3C89 -1 151 8 196 52Q210 65 217 76L108 154C86 132 61 132 24 132Q4 132 3 111L3 24Q3 5 22 3Z' },
    { x: 1082, y: 75, w: 175, h: 260, cx: '57%', cy: '55%', path: 'M112 3C153 35 173 78 172 125C173 184 136 236 48 257L3 143C23 119 15 105 3 86Z' },
    { x: 895, y: 205, w: 235, h: 135, cx: '44%', path: 'M24 3L187 3Q199 3 202 17L232 118C195 133 163 132 122 132L27 132Q8 132 8 111L3 25Q2 4 24 3Z' },
    { x: 710, y: 205, w: 200, h: 135 },
    { x: 520, y: 205, w: 195, h: 135 },
    { x: 335, y: 205, w: 190, h: 135 },
    { x: 135, y: 207, w: 205, h: 145, cx: '58%', path: 'M7 23C61 1 107 0 178 3Q201 4 201 25L198 115Q197 134 175 134L48 142Q29 144 25 125L3 42Q0 29 7 23Z' },
    { x: 0, y: 385, w: 250, h: 190, cx: '65%', cy: '57%', path: 'M4 24L145 3C152 28 173 42 216 45Q248 47 246 72L232 163Q229 186 206 187C101 190 21 135 6 62Q1 39 4 24Z' },
    { x: 238, y: 427, w: 220, h: 148 },
    { x: 447, y: 427, w: 205, h: 148 },
    { x: 642, y: 427, w: 205, h: 148 },
    { x: 837, y: 427, w: 205, h: 148 },
    { x: 1032, y: 423, w: 215, h: 152 },
  ];
  window.Alpine.data('KidsChallengeMap', () => ({
    orderedChallenges() {
      const challenges = this.getChallenges(null).slice();
      if (window.init.themeSettings?.challenge_order) return challenges;
      return challenges.sort((a, b) => a.id - b.id);
    },
    mapChallenges() {
      return this.orderedChallenges();
    },
    number(challenge) {
      return this.orderedChallenges().findIndex(c => c.id === challenge.id) + 1;
    },
    tile(index) {
      return tiles[index] || { x: 110 + ((index - 18) % 6) * 190, y: 630 + Math.floor((index - 18) / 6) * 160, w: 185, h: 140 };
    },
    position(index) {
      const tile = this.tile(index);
      return {
        '--tile-x': `${tile.x / 1440 * 100}%`, '--tile-y': `${tile.y / 650 * 100}%`,
        '--tile-width': `${tile.w / 1440 * 100}%`, '--tile-height': `${tile.h / 650 * 100}%`,
        '--content-x': tile.cx || '50%', '--content-y': tile.cy || '50%',
      };
    },
    viewBox(index) {
      const tile = this.tile(index);
      return `0 0 ${tile.w} ${tile.h}`;
    },
    tilePath(index) {
      const tile = this.tile(index);
      return tile.path || rectangle(tile.w, tile.h);
    },
    isEndpoint(challenge) {
      const all = this.orderedChallenges();
      return challenge.id === all[0]?.id || challenge.id === all[17]?.id;
    },
    icon(challenge) {
      if (challenge.type === 'hidden') return 'fa-lock';
      if (this.number(challenge) === 18) return 'fa-trophy';
      const category = (challenge.category || '').toLowerCase();
      const icons = {
        web: 'fa-code', forensics: 'fa-search', forensic: 'fa-search',
        rev: 'fa-microchip', reverse: 'fa-microchip', reversing: 'fa-microchip',
        pwn: 'fa-terminal', misc: 'fa-bug', crypto: 'fa-lock',
        cryptography: 'fa-lock', osint: 'fa-flag', welcome: 'fa-flag',
      };
      return icons[category] || 'fa-flag';
    },
    label(challenge) {
      const state = challenge.type === 'hidden' ? 'Недоступно' : `${challenge.value} баллов`;
      return `${this.number(challenge)}. ${challenge.name}, ${state}${challenge.solved_by_me ? ', решено' : ''}`;
    },
  }));
});
