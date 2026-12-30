import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { expect, it } from "vitest";
import { SceneAction } from "@/components/invitations/scene-action";
import { invitationTemplates } from "./editor-model";
import { directions, sceneDirection } from "./scene-direction";

it("gives every template an explicit composition, including the five printed cards", () => {
  const keys = invitationTemplates.map(({ id }) => id);
  expect(Object.keys(directions).sort()).toEqual(keys.sort());
  expect(sceneDirection("__proto__")).toBe(directions.classic);
  expect(sceneDirection("perla")).not.toEqual(sceneDirection("vie"));
  expect(sceneDirection("crampoane")[1]).toBe("kick");
  expect(sceneDirection("caiac")[1]).toBe("wake");
  expect(sceneDirection("bistro")[1]).toBe("steam");
});

it("distinguishes the combinations without relying on position, size or palette", () => {
  const used = new Map<string, string>();
  for (const [id, [camera, cue, , , , accent]] of Object.entries(directions)) {
    const key = [camera, cue, accent].join("/");
    expect(used.get(key), id + " repeats " + key).toBeUndefined();
    used.set(key, id);
  }
});

it("draws every cue on the painting and finishes it before the cover disappears", () => {
  for (const [id, direction] of Object.entries(directions)) {
    const [, , x, y, scale, second, sx, sy] = direction;
    for (const n of [x, y, ...(second ? [sx, sy] : [])]) {
      expect(n, id).toBeGreaterThan(0);
      expect(n, id).toBeLessThan(100);
    }
    expect(Math.abs(scale), id).toBeGreaterThan(0);
    const markup = renderToStaticMarkup(
      createElement(SceneAction, { direction, accent: "#876345" }),
    );
    expect(markup, id).not.toMatch(/NaN|undefined|<g transform="[^"]+"><\/g>/);
    const times = Array.from(
      markup.matchAll(/--start:([.\d]+);--span:([.\d]+)/g),
    );
    expect(times.length, id).toBeGreaterThan(0);
    for (const [, start, span] of times) {
      expect(+start + +span, id).toBeLessThanOrEqual(0.74);
    }
  }
});
