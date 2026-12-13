import { describe, expect, it } from "vitest";
import { createPracticeProgress, EXERCISES, practiceObservationDelay, practiceObserve, practiceTarget } from "./practice";

describe("browser practice targets", () => {
  it("spaces score observations by at least 350 ms", () => {
    expect(practiceObservationDelay(1_000, Number.NEGATIVE_INFINITY)).toBe(0);
    expect(practiceObservationDelay(1_000, 700)).toBe(50);
    expect(practiceObservationDelay(1_050, 700)).toBe(0);
  });

  it("keeps the six core exercise paths and adds public-domain song arrangements", () => {
    expect(EXERCISES.slice(0, 6).map(({ key }) => key)).toEqual(["free", "open", "g-major", "d-major", "a-minor", "chromatic"]);
    expect(EXERCISES.filter(({ key }) => key.startsWith("song:")).map(({ key }) => key)).toEqual(["song:ode", "song:twinkle", "song:frere", "song:greensleeves", "song:mary"]);
    expect(EXERCISES.find(({ key }) => key === "open")?.midiNotes).toEqual([55, 62, 69, 76]);
    expect(EXERCISES.find(({ key }) => key === "g-major")?.midiNotes).toEqual([55, 57, 59, 60, 62, 64, 66, 67, 69]);
    expect(EXERCISES.find(({ key }) => key === "d-major")?.midiNotes).toEqual([62, 64, 66, 67, 69, 71, 73, 74, 76]);
    expect(EXERCISES.find(({ key }) => key === "a-minor")?.midiNotes).toEqual([57, 59, 60, 62, 64, 65, 67, 69]);
    expect(EXERCISES.find(({ key }) => key === "chromatic")?.midiNotes).toEqual(Array.from({ length: 13 }, (_, index) => 55 + index));
  });

  it("uses the desktop 55-cent tolerance and advances only on a hit", () => {
    const exercise = EXERCISES.find(({ key }) => key === "g-major")!;
    const hit = { ...createPracticeProgress(), exercise };
    expect(practiceTarget(hit)).toBe(55);
    expect(practiceObserve(hit, 55.55, true)).toBe(true);
    expect(hit.hits).toBe(1);
    expect(hit.attempts).toBe(1);
    expect(practiceTarget(hit)).toBe(57);

    const miss = { ...createPracticeProgress(), exercise };
    expect(practiceObserve(miss, 55.56, true)).toBe(false);
    expect(miss.hits).toBe(0);
    expect(miss.attempts).toBe(1);
    expect(practiceTarget(miss)).toBe(55);
  });

  it("repeats a selected difficult phrase instead of advancing past it", () => {
    const exercise = EXERCISES.find(({ key }) => key === "song:ode")!;
    const loop = { ...createPracticeProgress(), exercise, targetIndex: 5, repeatStart: 2, repeatEnd: 6 };
    expect(practiceTarget(loop)).toBe(exercise.midiNotes[5]);
    expect(practiceObserve(loop, exercise.midiNotes[5], true)).toBe(true);
    expect(loop.targetIndex).toBe(2);
    expect(practiceTarget(loop)).toBe(exercise.midiNotes[2]);
  });

  it("does not score inactive or free-play observations", () => {
    const free = createPracticeProgress();
    expect(practiceObserve(free, 69, true)).toBeNull();
    expect(practiceObserve(free, 55, false)).toBeNull();
    expect(free.attempts).toBe(0);
    expect(practiceTarget(free)).toBeNull();
  });
});
