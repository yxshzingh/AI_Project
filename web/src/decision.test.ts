import { expect, test } from "vitest";
import { addOption, emptyNote, EXAMPLE, problem, removeOption, toRequest } from "./decision";

test("the example can be sent as it is", () => {
  expect(problem(EXAMPLE)).toBeNull();
  const r = toRequest(EXAMPLE);
  expect(r.options).toEqual(["Aero 14", "Forge 16", "Slate 15"]);
  expect(r.evidence.analyst.scores).toEqual({ "Aero 14": 0.9, "Forge 16": 0.75, "Slate 15": 0.6 });
  expect(Object.keys(r.evidence.critic.objections)).toEqual(["Aero 14"]);
  expect(r.evidence.critic.scores).toEqual({});
});

test("adding and removing an option keeps the notes lined up", () => {
  const added = addOption(EXAMPLE);
  expect(added.notes.critic).toHaveLength(4);
  const removed = removeOption(added, 0);
  expect(removed.options[0]).toBe("Forge 16");
  expect(removed.notes.critic[0]).toEqual(emptyNote());
  expect(removed.notes.specialist[1].against).toContain("3D software");
  expect(EXAMPLE.options).toHaveLength(3);
});

test("problems are explained", () => {
  expect(problem({ ...EXAMPLE, question: " " })).toMatch(/question/);
  expect(problem(addOption(EXAMPLE))).toMatch(/Name every option/);
  expect(problem({ ...EXAMPLE, options: ["A", "a", "B"] })).toMatch(/same name/);
  const rated = { ...EXAMPLE.notes, analyst: [{ rating: "11", against: "" }, emptyNote(), emptyNote()] };
  expect(problem({ ...EXAMPLE, notes: rated })).toMatch(/0 to 10/);
  const none = [emptyNote(), emptyNote(), emptyNote()];
  expect(problem({ ...EXAMPLE, notes: { analyst: none, critic: none, specialist: none } })).toMatch(/at least one/);
});
