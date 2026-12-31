export interface TemplateLobby {
  title: string;
  seconds: number;
}

export interface TemplateScore {
  player_id: string;
  name: string;
  score: number;
}

export interface TemplateGameView {
  title: string;
  phase: 'playing' | 'finished';
  remaining_ms?: number;
  leaderboard: TemplateScore[];
  your_score?: number;
}
