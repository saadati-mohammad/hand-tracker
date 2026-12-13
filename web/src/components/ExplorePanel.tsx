import type { SavedSession, SessionStats } from "../types";
import type { Exercise } from "../practice";
import { EXERCISES } from "../practice";
import { Icon } from "./Icons";
import { JamPanel } from "./JamPanel";
import type { useJam } from "../violin/useJam";

const SONG_KEYS = ["song:ode", "song:twinkle", "song:frere", "song:greensleeves", "song:mary"] as const;
const LESSONS = [
  { title: "lessonOpenTitle", body: "lessonOpenBody", exercise: "open" },
  { title: "lessonScaleTitle", body: "lessonScaleBody", exercise: "g-major" },
  { title: "lessonBowTitle", body: "lessonBowBody", exercise: "open" },
] as const;

export function ExplorePanel({ sessions, stats, t, onPractice, jam }: {
  sessions: SavedSession[];
  stats: SessionStats;
  t: (key: string) => string;
  onPractice: (exercise: Exercise) => void;
  jam: ReturnType<typeof useJam>;
}) {
  const songs = SONG_KEYS.map((key) => EXERCISES.find((exercise) => exercise.key === key)).filter((item): item is Exercise => Boolean(item));
  const weekNumber = Math.floor(Date.now() / (7 * 24 * 60 * 60 * 1000));
  const weeklySong = songs[(weekNumber % songs.length + songs.length) % songs.length] ?? songs[0];
  const playedNotes = sessions.reduce((sum, session) => sum + session.notesPlayed, stats.notesPlayed);
  const playedStrings = sessions.reduce((strings, session) => {
    for (const name of ["G", "D", "A", "E"] as const) if (session.stringsUsed[name] > 0) strings.add(name);
    return strings;
  }, new Set<string>(Object.entries(stats.stringsUsed).filter(([, count]) => count > 0).map(([name]) => name)));
  const achievements = [
    { key: "achievementFirst", earned: sessions.length > 0 || stats.notesPlayed > 0, icon: "sparkle" as const },
    { key: "achievementStrings", earned: playedStrings.size === 4, icon: "music" as const },
    { key: "achievementHundred", earned: playedNotes >= 100, icon: "chart" as const },
  ];

  const begin = (key: string) => {
    const exercise = EXERCISES.find((item) => item.key === key);
    if (exercise) onPractice(exercise);
  };

  return (
    <section className="explore-panel panel-section">
      <div className="panel-section-heading">
        <div><p className="eyebrow">{t("discover")}</p><h1>{t("discoverTitle")}</h1><p>{t("discoverSubtitle")}</p></div>
        <span className="panel-heading-icon"><Icon name="sparkles" size={20} /></span>
      </div>

      <section className="weekly-challenge-card" aria-labelledby="weekly-challenge-title">
        <div className="weekly-challenge-icon"><Icon name="target" size={20} /></div>
        <div className="weekly-challenge-copy">
          <span className="weekly-challenge-kicker">{t("weekChallenge")} · {t("challengeLocal")}</span>
          <h2 id="weekly-challenge-title">{t(weeklySong?.titleKey ?? "songOde")}</h2>
          <p>{t("weekChallengeBody")}</p>
        </div>
        <button className="button button-primary button-small" onClick={() => weeklySong && onPractice(weeklySong)}>{t("startChallenge")}<Icon name="arrow" size={15} /></button>
      </section>
      <p className="online-feature-note"><Icon name="lock" size={14} />{t("onlineFeatureNote")}</p>
      <JamPanel jam={jam} t={t} />

      <section className="explore-section" aria-labelledby="songs-title">
        <div className="explore-section-heading"><div><h2 id="songs-title">{t("songLibrary")}</h2><p>{t("songLibraryHint")}</p></div><span className="public-domain-label">{t("publicDomainNotice")}</span></div>
        <div className="song-card-grid">
          {songs.map((song, index) => (
            <article className="song-card" key={song.key}>
              <span className="song-card-index">{String(index + 1).padStart(2, "0")}</span>
              <span className="song-card-icon"><Icon name="music" size={18} /></span>
              <h3>{t(song.titleKey)}</h3>
              <p>{t("songPracticeHint")}</p>
              <button className="text-button" onClick={() => onPractice(song)}>{t("practiceThis")}<Icon name="arrow" size={14} /></button>
            </article>
          ))}
        </div>
      </section>

      <section className="explore-section" aria-labelledby="lessons-title">
        <div className="explore-section-heading"><div><h2 id="lessons-title">{t("lessonLibrary")}</h2><p>{t("lessonSubtitle")}</p></div></div>
        <div className="lesson-card-grid">
          {LESSONS.map((lesson, index) => (
            <article className="lesson-card" key={lesson.title}>
              <span className="lesson-card-index">{String(index + 1).padStart(2, "0")}</span>
              <div><h3>{t(lesson.title)}</h3><p>{t(lesson.body)}</p></div>
              <button className="button button-outline button-small" onClick={() => begin(lesson.exercise)}>{t("startLesson")}<Icon name="arrow" size={14} /></button>
            </article>
          ))}
        </div>
      </section>

      <section className="explore-section milestones-section" aria-labelledby="milestones-title">
        <div className="explore-section-heading"><div><h2 id="milestones-title">{t("achievements")}</h2><p>{t("localProgress")}</p></div></div>
        <div className="achievement-grid">
          {achievements.map((item) => <article className={`achievement-card ${item.earned ? "is-earned" : ""}`} key={item.key}>
            <span className="achievement-icon"><Icon name={item.earned ? "check" : item.icon} size={17} /></span>
            <strong>{t(item.key)}</strong>
            <small>{item.earned ? t("milestoneEarned") : t("milestoneLocked")}</small>
          </article>)}
        </div>
        <div className="achievement-summary"><span>{t("sessionsCompleted")}</span><strong>{sessions.length}</strong><span>{t("notesRecorded")}</span><strong>{playedNotes}</strong></div>
      </section>
    </section>
  );
}
