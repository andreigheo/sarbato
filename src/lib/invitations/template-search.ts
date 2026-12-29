import { datiniSearchTerms } from "./datini";
import { dorSearchTerms } from "./dor";
import { meleagSearchTerms } from "./meleag";
import { vatraSearchTerms } from "./vatra";
import { tindaSearchTerms } from "./tinda";
import { sezatoareSearchTerms } from "./sezatoare";
import { ulitaSearchTerms } from "./ulita";
import { colinaSearchTerms } from "./colina";
import { poianaSearchTerms } from "./poiana";
import { livretSearchTerms } from "./livret";
import { merindeSearchTerms } from "./merinde";
import { gusturiSearchTerms } from "./gusturi";
import { obsteSearchTerms } from "./obste";
import { pulsSearchTerms } from "./puls";
import { orizonturiSearchTerms } from "./orizonturi";
import { rostSearchTerms } from "./rost";
import { isScene, sceneCopy, scenes } from "./scenes";

export function templateKeywords(id: string) {
  const keywords =
    meleagSearchTerms(id) ||
    vatraSearchTerms(id) ||
    tindaSearchTerms(id) ||
    sezatoareSearchTerms(id) ||
    ulitaSearchTerms(id) ||
    colinaSearchTerms(id) ||
    poianaSearchTerms(id) ||
    livretSearchTerms(id) ||
    merindeSearchTerms(id) ||
    gusturiSearchTerms(id) ||
    obsteSearchTerms(id) ||
    pulsSearchTerms(id) ||
    orizonturiSearchTerms(id) ||
    datiniSearchTerms(id) ||
    rostSearchTerms(id) ||
    dorSearchTerms(id);
  if (isScene(id) && scenes[id].event === "fundraiser") {
    return `${keywords} ONG ONG-uri asociație asociații fundație strângere de fonduri caritate donații voluntariat`.trim();
  }
  return keywords;
}

const eventTerms = {
  wedding: "nuntă nunți",
  baptism: "botez botezuri",
  birthday: "zi de naștere aniversare birthday",
  anniversary: "aniversare",
  private_party: "petrecere privată",
  corporate: "corporate companie firmă",
  conference: "conferință",
  festival: "festival",
  fundraiser: "strângere de fonduri",
  other: "alte evenimente",
};

const aliases: Record<string, string> = {
  timbre: "save the date păstrați data rezervați data",
  arcade: "18 ani majorat",
  majorat: "18 ani majorat",
  timp: "nunta de argint",
  kintsugi: "nunta de argint",
  jubileu: "nunta de aur",
  cheie: "casă nouă mutare housewarming",
  mot: "tăierea moțului 1 an",
  suvita: "tăierea moțului 1 an",
  tatic: "baby shower viitorul tată",
  emisie: "webinar",
  padrini: "cerere nași de cununie",
  nasi: "cerere nași de cununie",
  cununa: "nuntă și botez 2 în 1",
  optclase: "clasa 8 clasa a opta",
  banchet: "clasa 12",
  secret: "petrecere surpriză",
  nasibotez: "cerere nași botez",
  bratara: "domnișoară domnișoare de onoare",
  promisiuni: "reînnoire jurăminte",
  mitzvah: "bar mitzvah bat mitzvah",
};

function normalize(value: string) {
  return value
    .normalize("NFD")
    .replace(/\p{M}/gu, "")
    .toLowerCase()
    .replace(/(\d)(?=an[i]?\b)/g, "$1 ")
    .replace(/[^a-z0-9]+/g, " ")
    .trim();
}

type Template = { id: string; name: string; description: string };

const anniversary =
  /\bnunta (?:de )?(argint|aur|diamant|lemn|hartie|cositor|portelan|cristal|rubin)\b/;
const prepositions = new Set([
  "a",
  "de",
  "la",
  "in",
  "si",
  "pentru",
  "cu",
  "din",
]);

function searchEntry<T extends Template>(template: T) {
  const { id, name, description } = template;
  const scene = isScene(id) ? scenes[id] : undefined;
  const title = normalize(name);
  // Only index the sample city. Street numbers must never match ages.
  const copy = sceneCopy[id as keyof typeof sceneCopy];
  const cities =
    copy && "locations" in copy
      ? copy.locations.items
          .map(({ address }) => address.split(",").slice(1).join(" "))
          .join(" ")
          .replace(/\d+/g, " ")
      : "";
  const subject = normalize(
    [description, aliases[id], scene?.eyebrow, templateKeywords(id)].join(" "),
  );
  const material = subject.match(anniversary)?.[1];
  const terms = normalize(
    [
      title,
      subject,
      scene?.action,
      scene?.names,
      cities,
      scene ? eventTerms[scene.event] : "modele generale",
      material ? "ani căsătorie căsnicie aniversare" : "",
    ].join(" "),
  );
  // Decades in art descriptions (e.g. „anii ’70”) are not birthday ages.
  const tokens = new Set(
    terms.replace(/\ban(?:ii|ilor) \d+\b/g, "").split(" "),
  );
  return { template, title, subject, terms, tokens, material };
}

/** Build the normalized index once, keeping the caller's gallery order for ties. */
export function createTemplateSearch<T extends Template>(
  templates: readonly T[],
) {
  const index = templates.map(searchEntry<T>);
  return (value: string): T[] => {
    const query = normalize(value);
    if (!query) return [...templates];
    const words = query.split(" ").filter((word) => !prepositions.has(word));
    if (!words.length)
      return templates.filter(({ name }) => normalize(name).startsWith(query));
    const material = query.match(anniversary)?.[1];
    const results: { template: T; score: number }[] = [];
    for (const entry of index) {
      // A silver wedding can have gold foil, and vice versa.
      if (material && entry.material !== material) continue;
      const matches = words.every((word) =>
        word.length <= 2 || /^\d+$/.test(word)
          ? entry.tokens.has(word)
          : entry.terms.includes(word),
      );
      if (!matches) continue;
      const score =
        entry.title === query
          ? 4
          : entry.title.startsWith(query)
            ? 3
            : entry.subject.includes(query)
              ? 2
              : entry.terms.includes(query)
                ? 1
                : 0;
      results.push({ template: entry.template, score });
    }
    return results
      .sort((a, b) => b.score - a.score)
      .map((result) => result.template);
  };
}
