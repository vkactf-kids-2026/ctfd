document.addEventListener('alpine:init', () => {
  window.Alpine.data('KidsScoreboard', () => ({
    standings: [],
    query: '',
    loaded: false,
    error: '',
    timer: null,
    updating: false,
    async init() {
      await this.update();
      this.timer = setInterval(() => this.update(), 60000);
    },
    destroy() {
      clearInterval(this.timer);
    },
    async update() {
      if (this.updating) return;
      this.updating = true;
      try {
        const response = await window.CTFd.fetch('/api/v1/scoreboard');
        if (!response.ok) throw new Error('Scoreboard request failed');
        const result = await response.json();
        if (!result.success || !Array.isArray(result.data)) throw new Error('Invalid scoreboard response');
        this.standings = result.data;
        this.loaded = true;
        this.error = '';
      } catch (error) {
        this.error = 'Не удалось обновить рейтинг. Попробуйте ещё раз.';
      } finally {
        this.updating = false;
      }
    },
    rows() {
      const query = this.query.trim().toLocaleLowerCase();
      return query
        ? this.standings.filter(standing => standing.name.toLocaleLowerCase().includes(query))
        : this.standings.slice(3);
    },
  }));
});
