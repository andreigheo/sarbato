import type { InvitationDesign } from "./editor-model";

export type Camera =
  | "beat"
  | "bounce"
  | "burst"
  | "descend"
  | "dolly"
  | "drift"
  | "east"
  | "glide"
  | "lift"
  | "orbit"
  | "pulse"
  | "rise"
  | "rush"
  | "settle"
  | "snap"
  | "still"
  | "swing"
  | "tide"
  | "tilt"
  | "west";
export type Cue =
  | "arch"
  | "arrow"
  | "atoms"
  | "balloons"
  | "balls"
  | "beacon"
  | "beat"
  | "bee"
  | "bells"
  | "birds"
  | "blossom"
  | "blueprint"
  | "bolt"
  | "bounce"
  | "break"
  | "strike"
  | "bubbles"
  | "bullseye"
  | "burst"
  | "butterfly"
  | "caps"
  | "castle"
  | "chart"
  | "chime"
  | "clash"
  | "clock"
  | "cogs"
  | "columns"
  | "compass"
  | "crane"
  | "current"
  | "cursor"
  | "dice"
  | "domino"
  | "dove"
  | "dragonfly"
  | "drops"
  | "dust"
  | "embers"
  | "facets"
  | "feather"
  | "film"
  | "fireflies"
  | "fireworks"
  | "flags"
  | "flame"
  | "flash"
  | "flicker"
  | "flock"
  | "frames"
  | "glimmer"
  | "glint"
  | "golf"
  | "grid"
  | "grooves"
  | "gulls"
  | "hairline"
  | "hammer"
  | "handwriting"
  | "heart"
  | "heartbeat"
  | "hoop"
  | "hourglass"
  | "ink"
  | "iris"
  | "kick"
  | "kite"
  | "lanterns"
  | "lasers"
  | "leaves"
  | "maple"
  | "melt"
  | "meteor"
  | "mirrorball"
  | "mobile"
  | "moon"
  | "network"
  | "notes"
  | "pages"
  | "paint"
  | "parcel"
  | "paws"
  | "petals"
  | "pipes"
  | "pixels"
  | "planes"
  | "planets"
  | "poles"
  | "polish"
  | "pollen"
  | "rain"
  | "rainbow"
  | "rays"
  | "ribbon"
  | "rings"
  | "rocket"
  | "rope"
  | "sail"
  | "scan"
  | "score"
  | "seeds"
  | "serve"
  | "shaft"
  | "shutter"
  | "slalom"
  | "smoke"
  | "snow"
  | "sound"
  | "speed"
  | "spiral"
  | "spokes"
  | "spot"
  | "sprinkles"
  | "sprout"
  | "stars"
  | "steam"
  | "steps"
  | "stitch"
  | "streamers"
  | "strings"
  | "stringsong"
  | "surf"
  | "swallows"
  | "swans"
  | "tape"
  | "thread"
  | "throw"
  | "tracks"
  | "trail"
  | "treasure"
  | "volley"
  | "wake"
  | "waveform"
  | "wheel";

// Anchor points are measured on the second painting in percent.
// A negative scale mirrors the action, without reflecting the scenery.
export type Direction = readonly [
  camera: Camera,
  cue: Cue,
  x: number,
  y: number,
  scale: number,
  ...accent: [] | [Cue, number, number],
];
type Template = InvitationDesign["template"];
export const directions: Record<Template, Direction> = {
  intrebare: ["dolly", "glimmer", 51, 56, 0.85, "fireflies", 49, 67],
  promisiuni: ["glide", "blossom", 29, 28, 0.95, "swans", 55, 55],
  bratara: ["descend", "petals", 65, 34, 1.25],
  butoni: ["east", "shaft", 79, 16, -1, "glint", 32, 78],
  masaindoi: ["west", "leaves", 18, 23, 0.72, "flame", 52, 49],
  veste: ["swing", "mobile", 56, 24, 0.8],
  nasibotez: ["rise", "rays", 52, 19, 0.8, "dove", 52, 48],
  doistele: ["drift", "stars", 52, 32, 1.18],
  turtita: ["still", "butterfly", 57, 42, -0.9],
  bunvenit: ["glide", "bee", 36, 42, 0.95, "pollen", 66, 23],
  casetofon: ["beat", "lasers", 48, 10, 1.1, "beat", 50, 68],
  douazeci: ["orbit", "fireworks", 65, 22, 1],
  saptezeci: ["east", "pollen", 38, 48, 0.9, "butterfly", 51, 37],
  nouazeci: ["settle", "notes", 51, 63, -0.78, "flame", 28, 48],
  secret: ["bounce", "streamers", 59, 32, 0.86],
  hartiean: ["lift", "lanterns", 45, 45, 0.9],
  lemnan: ["west", "birds", 64, 28, 0.9, "smoke", 30, 39],
  deceniu: ["tilt", "glint", 33, 65, 1.2],
  portelan20: ["drift", "steam", 63, 58, 1.12],
  diamant60: ["descend", "facets", 50, 24, 1],
  optclase: ["rise", "balloons", 34, 49, 1.3],
  banchet: ["orbit", "mirrorball", 50, 30, 1],
  alumni: ["dolly", "chime", 51, 40, 0.87, "birds", 70, 17],
  firma: ["burst", "streamers", 35, 33, 1.4],
  mossecret: ["descend", "snow", 52, 38, 0.96, "glint", 36, 28],
  primazi: ["dolly", "planes", 51, 37, 0.9],
  onlineconf: ["orbit", "network", 47, 27, 1.05],
  punti: ["east", "stitch", 50, 69, 1.2],
  iftar: ["still", "moon", 62, 25, 0.75, "flame", 18, 60],
  mitzvah: ["rise", "facets", 52, 28, 0.72, "rays", 52, 41],
  crampoane: ["rush", "kick", 50, 63, 1.03],
  handbal: ["east", "throw", 46, 37, 1.06],
  volei: ["drift", "volley", 52, 32, -0.97],
  paleta: ["snap", "bounce", 48, 62, 0.92],
  padel: ["west", "serve", 50, 45, -0.87],
  biliard: ["tilt", "break", 63, 54, 0.83],
  tinta: ["snap", "bullseye", 51, 38, 0.8],
  kimono: ["still", "ink", 51, 32, 0.86],
  manusa: ["beat", "clash", 47, 58, 1.15],
  carabina: ["rise", "rope", 63, 37, 1],
  schi: ["rush", "slalom", 49, 62, 0.9, "snow", 51, 22],
  caiac: ["tide", "wake", 47, 63, 1.24],
  busolaverde: ["east", "trail", 65, 56, 0.82],
  lanterna: ["rise", "embers", 50, 75, 0.88, "meteor", 62, 28],
  maraton: ["rush", "tape", 49, 56, 1],
  ritmica: ["swing", "ribbon", 49, 43, 1.17],
  sahrapid: ["west", "clock", 40, 33, 0.86],
  golf: ["glide", "golf", 46, 51, 0.94],
  velodrom: ["orbit", "speed", 58, 51, -0.97],
  arcasi: ["snap", "arrow", 32, 41, -1],
  receptie: ["tilt", "chime", 54, 22, 0.7],
  cabanaalba: ["dolly", "snow", 50, 34, 1.13, "smoke", 61, 46],
  sauna: ["rise", "steam", 47, 68, 1.4],
  unghii: ["east", "polish", 48, 62, 0.87],
  cosmetica: ["settle", "petals", 34, 29, -0.96],
  lentile: ["snap", "iris", 45, 48, 1.16],
  veterinar: ["bounce", "paws", 66, 71, -0.79],
  lesa: ["swing", "butterfly", 43, 37, 1],
  croitorie: ["west", "thread", 39, 61, 1.18],
  cercei: ["tilt", "facets", 67, 61, 0.85],
  piele: ["still", "thread", 43, 72, 0.9],
  mobila: ["dolly", "blueprint", 52, 53, 0.87],
  plante: ["rise", "sprout", 47, 59, 1.12],
  viniluri: ["orbit", "grooves", 56, 66, 0.87],
  atelierfoto: ["snap", "shutter", 55, 49, 1],
  incarcare: ["rush", "current", 47, 57, 0.96],
  spalatorie: ["burst", "bubbles", 48, 70, 1.27],
  pensiune: ["west", "birds", 65, 19, -0.78, "pollen", 30, 68],
  locjoaca: ["bounce", "balls", 44, 66, 1.23],
  depozit: ["lift", "parcel", 52, 53, 1.1],
  aplaud: ["dolly", "spot", 55, 43, 1.4],
  marioneta: ["swing", "strings", 51, 37, 0.95],
  improv: ["beat", "dice", 49, 57, 1],
  comedie: ["tilt", "spot", 46, 40, 0.85],
  cor: ["rise", "score", 49, 36, -0.96],
  fanfarista: ["east", "notes", 46, 47, 1.26],
  orgabiserica: ["lift", "pipes", 52, 44, 1.07],
  violoncel: ["drift", "stringsong", 42, 46, 1.1],
  taraf: ["swing", "notes", 60, 58, -0.73],
  rock: ["beat", "bolt", 62, 31, 1.18],
  casti: ["rush", "beat", 52, 65, 0.91],
  poezie: ["still", "handwriting", 48, 54, 0.94],
  benzi: ["bounce", "burst", 47, 31, 1.1],
  librarie: ["descend", "pages", 52, 54, 0.95],
  hartie: ["east", "ink", 49, 66, 0.72],
  expo: ["west", "frames", 47, 43, 1.05],
  negativ: ["snap", "film", 55, 44, 1],
  muzeu: ["rise", "columns", 51, 49, 1.03],
  lutars: ["tilt", "spiral", 47, 66, 0.93],
  banda: ["dolly", "flicker", 51, 40, 1.14],
  binecuvantare: ["descend", "feather", 42, 33, 1.08],
  amintirea: ["still", "flame", 39, 69, 0.83, "dust", 50, 35],
  reculegere: ["glide", "dove", 36, 29, 0.92],
  mir: ["rise", "shaft", 60, 23, -0.95],
  confirmare: ["dolly", "rays", 45, 28, 0.84],
  hram: ["rise", "chime", 70, 27, 0.99],
  sfintire: ["lift", "drops", 50, 62, 0.91],
  craciun: ["drift", "snow", 73, 22, 0.56, "glint", 29, 29],
  nicolae: ["west", "snow", 76, 25, 0.59],
  valentin: ["still", "heart", 52, 51, 0.72, "petals", 36, 25],
  optmartie: ["east", "blossom", 46, 34, 1.18],
  copilarie: ["bounce", "kite", 61, 30, -0.85],
  bunic: ["settle", "steam", 60, 61, 0.63],
  verisori: ["swing", "stitch", 48, 17, 0.84],
  rasfat: ["settle", "stars", 59, 41, 0.83],
  burlaci: ["lift", "embers", 55, 72, 1.18],
  padrini: ["west", "petals", 56, 37, 0.87, "steam", 43, 64],
  tatic: ["rise", "flags", 60, 21, 0.88],
  admitere: ["burst", "caps", 50, 34, 1.25],
  intoarcere: ["west", "smoke", 64, 51, -0.85, "birds", 42, 21],
  ecuson: ["glide", "scan", 47, 54, 0.89],
  rezident: ["rise", "caps", 48, 49, 0.88],
  doctorat: ["tilt", "handwriting", 46, 61, 0.88],
  stiinta: ["orbit", "atoms", 50, 74, 0.78],
  startup: ["rush", "rocket", 52, 44, 1.2],
  afaceri: ["east", "hourglass", 52, 53, 0.75],
  coaching: ["lift", "steps", 51, 47, 0.9],
  tastatura: ["snap", "cursor", 62, 30, 0.85],
  produs: ["burst", "rings", 48, 65, 1.02],
  podcastlive: ["beat", "waveform", 50, 27, 1.21],
  presa: ["west", "flash", 53, 53, 1],
  fabrici: ["east", "cogs", 53, 29, 0.8],
  sediu: ["lift", "blueprint", 61, 43, 0.9],
  retragere: ["tide", "sail", 45, 71, 0.78],
  voluntari: ["swing", "heart", 69, 64, 0.67],
  mentor: ["glide", "beacon", 23, 25, 0.96],
  sindicat: ["pulse", "sound", 38, 31, -0.75],
  urbanism: ["descend", "grid", 51, 62, 1.1],
  bilant: ["lift", "chart", 56, 46, 0.75],
  licitatie: ["beat", "hammer", 48, 54, 1.1],
  gogosi: ["bounce", "sprinkles", 47, 57, 0.82],
  dinoatelier: ["beat", "tracks", 52, 65, 0.97],
  constructii: ["lift", "crane", 51, 33, 0.91],
  pirat: ["tide", "treasure", 47, 45, 0.85],
  unicorn: ["glide", "rainbow", 55, 30, 0.9],
  sirena: ["drift", "bubbles", 49, 61, 1.06],
  spatiu: ["orbit", "planets", 46, 27, 0.88],
  basme: ["dolly", "castle", 52, 41, 0.87],
  gaming: ["snap", "pixels", 50, 43, 1.1],
  masina: ["rush", "speed", 46, 57, 1.4],
  magnet: ["swing", "poles", 54, 43, 1],
  portelanrece: ["tilt", "blossom", 46, 56, 0.67],
  cort: ["rise", "embers", 44, 64, 0.73],
  cerc: ["west", "paint", 47, 58, 0.98],
  moriscaapa: ["tide", "wheel", 69, 49, 0.7],
  gospodari: ["descend", "steam", 46, 69, 1.06],
  bostan: ["east", "leaves", 56, 30, 1.25],
  steag: ["glide", "flags", 39, 42, 1.16],
  colind: ["glide", "snow", 50, 39, 1.23, "stars", 36, 26],
  masti: ["beat", "bells", 55, 49, 0.85],
  pulsar: ["pulse", "heartbeat", 50, 38, 0.98],
  traduceri: ["east", "waveform", 48, 59, 0.85],
  solartech: ["tilt", "rays", 80, 13, 1.07, "glint", 32, 65],
  emisie: ["dolly", "sound", 37, 37, 1.18],
  croi: ["snap", "thread", 55, 56, -0.86],
  picatura: ["tide", "drops", 50, 57, 1.27],
  barbier: ["lift", "spiral", 36, 42, 0.92],
  gantera: ["beat", "steps", 46, 58, 1.14],
  macheta: ["glide", "blueprint", 43, 41, 1.2],
  volan: ["rush", "wheel", 51, 65, 0.99],
  clopotelmic: ["swing", "bells", 50, 20, 0.86, "snow", 47, 45],
  boboci: ["burst", "mirrorball", 50, 23, 1.22],
  meserii: ["descend", "planes", 49, 34, -0.8],
  creta: ["west", "handwriting", 54, 28, 0.71],
  condei: ["dolly", "feather", 65, 34, -0.85],
  onomastica: ["drift", "blossom", 41, 23, 0.83],
  surpriza: ["bounce", "balloons", 52, 54, 0.81],
  patruzeci: ["tide", "bubbles", 44, 61, 0.7, "glint", 73, 32],
  cincizeci: ["descend", "rays", 49, 11, 0.96],
  album: ["snap", "flash", 58, 48, 0.89],
  capsuni: ["east", "bee", 45, 63, -0.76],
  tractor: ["west", "birds", 47, 33, 1.09],
  prisaca: ["dolly", "bee", 56, 52, 1.1, "rays", 23, 44],
  dalii: ["drift", "butterfly", 44, 45, 0.94],
  teasc: ["tilt", "leaves", 43, 21, -0.88],
  ghiozdan: ["bounce", "planes", 55, 43, -0.92],
  puiet: ["rise", "sprout", 48, 66, 0.83, "rays", 78, 21],
  culoar: ["rush", "wake", 51, 57, 0.83],
  maluri: ["tide", "birds", 51, 21, 1.15, "drops", 62, 65],
  bibliobuz: ["west", "pages", 61, 47, -0.73, "leaves", 41, 23],
  adunare: ["dolly", "shaft", 22, 17, 1.22],
  binoclu: ["glide", "birds", 64, 34, -0.87],
  olarit: ["still", "spiral", 31, 60, 0.73],
  fatada: ["still", "blueprint", 49, 55, 1.1],
  scara: ["drift", "leaves", 61, 36, -1.13],
  reparatii: ["orbit", "cogs", 56, 45, 0.85],
  seminte: ["drift", "seeds", 34, 31, 0.89],
  proiector: ["still", "flicker", 51, 36, 0.76],
  troc: ["east", "thread", 54, 37, 1.05],
  vecini: ["east", "flags", 45, 22, 0.87],
  baric: ["still", "glint", 47, 70, 0.91],
  spumant: ["rise", "bubbles", 44, 65, 0.96],
  orb: ["tilt", "grooves", 49, 28, 1],
  cas: ["glide", "swallows", 43, 19, 0.84],
  ulei: ["west", "leaves", 18, 23, 1.02],
  clopot: ["descend", "flame", 47, 60, 1.04],
  bistro: ["dolly", "steam", 34, 60, 0.78, "glint", 55, 35],
  pizza: ["rush", "embers", 52, 62, 1.35],
  terasaverde: ["drift", "fireflies", 42, 39, 0.75],
  prajitorie: ["east", "steam", 57, 63, -0.98],
  maia: ["rise", "dust", 50, 62, 1.1],
  trufe: ["descend", "glint", 38, 40, 0.87],
  bere: ["bounce", "bubbles", 38, 52, 1.14],
  mixolog: ["beat", "drops", 64, 49, 0.84],
  pescarie: ["tide", "birds", 32, 17, 0.95, "wake", 56, 65],
  jar: ["pulse", "embers", 65, 57, 1.09],
  toamna: ["glide", "maple", 52, 24, -1.24],
  gelato: ["lift", "sprinkles", 58, 44, 1.05],
  ciuperci: ["still", "steam", 48, 61, 0.82, "dust", 29, 38],
  ospat: ["dolly", "lanterns", 51, 32, 0.85],
  corvin: ["rise", "birds", 67, 21, -0.9],
  gutui: ["glide", "leaves", 26, 19, 0.86],
  scoica: ["drift", "surf", 53, 49, 0.92],
  tandem: ["east", "wheel", 47, 61, 0.82],
  salba: ["swing", "facets", 36, 42, 0.71],
  bursuc: ["descend", "leaves", 53, 38, 1.31],
  libelula: ["drift", "dragonfly", 57, 42, 1.05],
  avionas: ["rise", "planes", 48, 31, 1.13],
  albinuta: ["swing", "bee", 48, 50, -0.91],
  testoasa: ["tide", "bubbles", 45, 69, 0.8, "rays", 66, 13],
  teatru: ["still", "spot", 46, 59, 1.1],
  mesteacan: ["east", "pollen", 42, 34, 1.15],
  razboi: ["lift", "stitch", 44, 64, 1.11],
  telefon: ["swing", "sound", 27, 52, 0.84],
  cicoare: ["glide", "butterfly", 33, 52, 0.92],
  castor: ["rush", "drops", 44, 59, 0.79],
  lingurita: ["lift", "glint", 36, 52, 1.28],
  leut: ["tilt", "flags", 49, 31, -0.78],
  balerina: ["orbit", "ribbon", 48, 54, 0.96],
  zmeurel: ["west", "bee", 42, 53, 0.79],
  berlina: ["rush", "trail", 46, 58, -1.2],
  lalele: ["lift", "petals", 37, 31, 1.08],
  orologiu: ["lift", "clock", 73, 32, 0.81],
  paunita: ["east", "feather", 54, 36, 1.12],
  glob: ["drift", "snow", 46, 51, 1.23],
  bufnita: ["still", "fireflies", 53, 48, 0.81],
  vidra: ["glide", "drops", 65, 72, 0.84],
  nucuta: ["swing", "wheel", 72, 46, 0.75],
  magarus: ["tilt", "bells", 41, 39, -0.9],
  morisca: ["glide", "kite", 54, 33, 0.9],
  tramvai: ["rush", "blossom", 28, 21, 1.27],
  clop: ["west", "shaft", 36, 22, 0.87],
  vioara: ["tilt", "stringsong", 42, 58, 0.97, "flame", 34, 62],
  rasarit: ["rise", "rays", 24, 30, 0.95],
  floaredecolt: ["tilt", "snow", 57, 44, -0.91],
  ratusca: ["glide", "wake", 43, 68, -0.86],
  papadie: ["glide", "seeds", 27, 59, 1.17],
  delfin: ["west", "surf", 48, 72, 0.74],
  melc: ["dolly", "spiral", 44, 53, 0.76],
  puisor: ["bounce", "feather", 54, 49, -0.82],
  inima: ["dolly", "heart", 50, 38, 0.82],
  gramofon: ["glide", "notes", 45, 48, -0.89],
  ascensor: ["lift", "stars", 52, 25, 1.2],
  hortensii: ["lift", "blossom", 53, 40, -0.97],
  telecabina: ["rise", "trail", 50, 41, -0.96],
  cocosel: ["east", "rays", 19, 24, 0.84],
  lebada: ["tide", "swans", 51, 64, 0.93],
  motan: ["still", "paws", 52, 69, 0.8],
  titirez: ["orbit", "spiral", 52, 52, 1.05],
  aerostat: ["rise", "swallows", 66, 24, 0.77],
  cartepostala: ["west", "planes", 53, 31, 0.76],
  potcoava: ["glide", "tracks", 49, 63, -0.93],
  nalba: ["east", "butterfly", 44, 38, 1.1],
  vinoteca: ["tilt", "glint", 32, 56, 1.02, "birds", 64, 23],
  roata: ["tilt", "rays", 62, 26, 0.81],
  vulpisor: ["bounce", "leaves", 36, 32, -0.85],
  broscuta: ["swing", "drops", 48, 61, 0.89],
  lacramioare: ["drift", "feather", 45, 28, 0.72],
  mure: ["drift", "bee", 49, 44, 1.06],
  steluta: ["rise", "stars", 61, 19, 1.04, "snow", 43, 46],
  frivolite: ["settle", "thread", 63, 58, 1.02],
  ateneu: ["dolly", "columns", 50, 48, 0.89],
  salcie: ["tide", "dragonfly", 53, 56, -0.92],
  cobza: ["east", "score", 47, 45, 1.15],
  iris: ["still", "moon", 82, 13, 0.86, "stars", 43, 23],
  iepuras: ["bounce", "tracks", 54, 59, 0.82],
  casuta: ["glide", "smoke", 67, 38, 0.88],
  candela: ["lift", "flame", 37, 63, 1.2],
  buburuza: ["rush", "butterfly", 57, 39, -0.88],
  norisor: ["drift", "snow", 50, 49, 0.85, "moon", 46, 22],
  cucuteni: ["rise", "spiral", 50, 47, 1.12],
  oradea: ["rise", "facets", 50, 25, 0.84],
  bumbac: ["still", "stitch", 49, 52, 0.91],
  mocanita: ["west", "smoke", 69, 37, -1.2],
  magnolia: ["glide", "petals", 36, 26, 1.12],
  mioara: ["drift", "birds", 52, 21, 1.05],
  velier: ["west", "sail", 66, 57, -0.89],
  ghiocei: ["rise", "snow", 56, 40, 0.99],
  veverita: ["swing", "leaves", 55, 29, -1.21],
  porumbel: ["lift", "dove", 47, 40, 1.06],
  moara: ["tilt", "wheel", 53, 46, 0.98],
  liliac: ["drift", "petals", 47, 26, -0.91],
  cazanele: ["rush", "birds", 47, 36, -0.93, "wake", 50, 65],
  brosa: ["still", "facets", 51, 51, 0.79],
  salina: ["descend", "glimmer", 59, 67, 1.23],
  ursulet: ["bounce", "bee", 43, 43, -0.9],
  marama: ["glide", "feather", 55, 42, -0.7],
  morarita: ["east", "wake", 46, 58, 1.02],
  opinci: ["tilt", "stitch", 47, 56, 0.87],
  licurici: ["rise", "fireflies", 50, 55, 1.19],
  scoarta: ["rise", "stitch", 51, 39, 1.23],
  peles: ["glide", "snow", 50, 32, -0.95],
  faleza: ["tide", "birds", 67, 19, 1.03],
  verighete: ["orbit", "glint", 48, 46, 0.94],
  oas: ["lift", "thread", 52, 62, 0.92],
  pelican: ["drift", "wake", 44, 64, 0.93],
  scutec: ["settle", "feather", 29, 33, 0.91],
  mosor: ["orbit", "thread", 43, 51, 1.1],
  strugurel: ["dolly", "leaves", 49, 26, 0.98],
  clopotel: ["rise", "bells", 56, 41, 0.93, "snow", 46, 58],
  plosca: ["west", "pollen", 55, 27, -1.05],
  targu: ["lift", "birds", 52, 31, 0.82],
  cetate: ["dolly", "clock", 53, 24, 0.74],
  batic: ["descend", "thread", 65, 54, 0.81],
  salcam: ["west", "blossom", 41, 35, 1.04],
  trusou: ["descend", "ribbon", 48, 43, 0.83],
  ciocarlie: ["glide", "score", 35, 33, 0.78],
  iedut: ["bounce", "butterfly", 34, 39, -0.96],
  cerb: ["still", "moon", 70, 14, 0.94, "fireflies", 48, 53],
  cirese: ["still", "bee", 48, 48, -0.8],
  colac: ["tilt", "steam", 44, 48, 0.83],
  brancovenesc: ["dolly", "dove", 50, 36, -0.93],
  naframa: ["west", "stitch", 46, 67, 1.16],
  lautari: ["swing", "stringsong", 55, 48, -0.84],
  dunare: ["tide", "glimmer", 40, 61, 0.91, "birds", 62, 22],
  ursitoare: ["glide", "stars", 52, 30, 0.82],
  calut: ["bounce", "smoke", 54, 49, -0.76],
  sanziene: ["east", "butterfly", 48, 25, 0.81, "pollen", 32, 44],
  saniuta: ["rush", "snow", 48, 47, 1.17],
  scalda: ["tide", "petals", 47, 33, 1.02, "drops", 38, 47],
  altita: ["settle", "stitch", 50, 48, 1.31],
  leagan: ["swing", "birds", 54, 24, 1],
  busuioc: ["still", "shaft", 66, 16, -0.75],
  zestre: ["tilt", "thread", 49, 49, 0.87],
  ulcior: ["still", "blossom", 46, 25, 0.71],
  randunica: ["rush", "swallows", 44, 38, 1.22],
  hora: ["orbit", "stitch", 47, 56, -1.09],
  spice: ["west", "glint", 44, 43, 0.72],
  suvita: ["still", "ribbon", 51, 49, -0.89],
  cununa: ["rise", "moon", 35, 14, 0.84],
  rubin40: ["dolly", "facets", 43, 46, 0.66],
  pinata: ["swing", "streamers", 51, 39, 1.19],
  cafea: ["glide", "steam", 45, 60, 0.93],
  pescuit: ["snap", "drops", 53, 51, 1.2],
  ferma: ["east", "tracks", 54, 58, 0.78],
  capsula: ["rise", "meteor", 47, 31, 1.09],
  pictura: ["glide", "paint", 39, 48, 1.11],
  motocicleta: ["glide", "speed", 51, 47, -1.25],
  sushi: ["west", "steam", 43, 54, -0.75],
  croaziera: ["east", "glimmer", 43, 69, 1.1],
  cristal15: ["glide", "facets", 56, 48, 0.94],
  timbre: ["still", "sail", 48, 67, 1.01],
  safari: ["west", "flock", 49, 25, 0.9],
  opera: ["lift", "spot", 55, 42, 0.91],
  baschet: ["snap", "hoop", 52, 28, 0.95],
  inghetata: ["drift", "sprinkles", 35, 47, 0.9],
  domino: ["tilt", "domino", 49, 44, 1.14],
  scoala: ["rise", "bells", 49, 28, 0.75],
  angrenaj: ["snap", "cogs", 52, 36, 1.07],
  lumini: ["tide", "bubbles", 52, 62, 1.19],
  paste: ["still", "flame", 43, 39, 0.94],
  patine: ["glide", "slalom", 53, 64, -1],
  laborator: ["pulse", "atoms", 57, 43, 1.12, "bubbles", 41, 52],
  hipic: ["rush", "tracks", 49, 57, 1.11],
  florarie: ["east", "petals", 36, 27, -0.76],
  bowling: ["snap", "strike", 52, 44, 1.06],
  submarin: ["lift", "bubbles", 57, 57, 1.13],
  caseta: ["swing", "waveform", 50, 55, 0.9],
  rulota: ["west", "trail", 49, 52, 1.07],
  cacao: ["east", "glint", 56, 39, 0.9],
  delta: ["drift", "swans", 41, 53, 1.1],
  gemeni: ["swing", "stars", 52, 36, 0.76],
  gradinita: ["rise", "rainbow", 48, 28, 0.93],
  pian: ["still", "pipes", 51, 54, 0.89],
  detectiv: ["tilt", "shaft", 54, 28, 0.88],
  tenis: ["snap", "serve", 49, 46, 1.04],
  western: ["tilt", "rope", 47, 53, 1.1],
  tabara: ["still", "embers", 43, 54, 0.77, "meteor", 57, 25],
  zmeie: ["rise", "kite", 48, 34, 0.99],
  brutar: ["east", "dust", 53, 56, 1.22],
  mot: ["snap", "ribbon", 46, 46, 1],
  sakura: ["swing", "petals", 43, 26, -0.97],
  carte: ["lift", "stars", 52, 47, 1.08, "pages", 44, 61],
  stejar: ["still", "sprout", 52, 53, 0.94],
  aur: ["still", "glint", 56, 56, 0.92, "petals", 31, 28],
  robot: ["bounce", "pixels", 52, 45, 0.98],
  struguri: ["settle", "birds", 53, 25, -0.8],
  tango: ["rush", "ribbon", 48, 51, -1.19],
  stea: ["still", "snow", 47, 36, 1.07, "glint", 42, 49],
  miere: ["swing", "sprinkles", 52, 42, 0.98],
  cabana: ["dolly", "snow", 51, 43, 1.14],
  rodie: ["rise", "moon", 61, 19, 0.84, "glimmer", 53, 65],
  miel: ["swing", "feather", 46, 41, 1.03],
  santier: ["east", "crane", 51, 34, 1.22],
  balet: ["rise", "ribbon", 48, 49, 1.12],
  radacini: ["rise", "leaves", 44, 23, 1.04],
  nasi: ["tilt", "flame", 51, 31, 0.94],
  piscina: ["descend", "drops", 61, 53, 0.96],
  pedale: ["rush", "spokes", 51, 53, 0.89],
  lut: ["glide", "spiral", 43, 63, 0.83],
  cheie: ["dolly", "glint", 52, 40, 0.87],
  busola: ["glide", "compass", 40, 35, -1.04],
  martisor: ["still", "melt", 50, 51, 0.76],
  turta: ["settle", "snow", 49, 26, 0.87, "glint", 62, 49],
  labute: ["swing", "paws", 51, 60, 1.07],
  regata: ["rush", "surf", 58, 48, 0.9],
  moda: ["glide", "thread", 46, 48, -1.11],
  abis: ["descend", "bubbles", 42, 62, 1.03],
  ramen: ["east", "lanterns", 45, 43, 1.09],
  karaoke: ["beat", "lasers", 57, 13, 1.15],
  origami: ["east", "swallows", 43, 35, 1.16],
  zmeu: ["swing", "kite", 61, 31, 0.89],
  santorini: ["west", "petals", 31, 28, -0.87],
  linogravura: ["glide", "rays", 49, 17, 1.05],
  tipar: ["lift", "pages", 48, 56, 1.02],
  circuit: ["orbit", "current", 49, 41, 1.08],
  lotus: ["still", "drops", 48, 56, 1.11],
  carnaval: ["swing", "spot", 48, 38, 1.1],
  role: ["beat", "speed", 52, 57, 1.04],
  vulpe: ["still", "leaves", 42, 29, 0.85],
  majorat: ["burst", "flame", 52, 22, 1.09, "streamers", 51, 31],
  argint: ["tide", "moon", 53, 19, 1.08, "glimmer", 48, 52],
  catalog: ["east", "handwriting", 47, 42, 0.86],
  lampioane: ["rise", "lanterns", 52, 51, 1.27],
  eclipsa: ["orbit", "meteor", 53, 32, -0.98],
  decou: ["dolly", "arch", 46, 26, 1.11],
  maramures: ["glide", "blossom", 29, 23, -0.93],
  lavanda: ["west", "butterfly", 49, 51, 0.96],
  ploaie: ["drift", "rain", 51, 34, 1],
  safir: ["snap", "facets", 51, 45, 0.82],
  casmir: ["still", "mobile", 52, 35, 0.92],
  portelan: ["west", "swallows", 56, 32, -0.92],
  lauri: ["lift", "shaft", 61, 18, -0.97],
  vernissage: ["orbit", "frames", 50, 49, 0.85],
  forum: ["west", "grid", 57, 49, 0.89],
  domeniu: ["dolly", "blossom", 48, 20, 1.15],
  cala: ["still", "petals", 43, 37, 0.91],
  voal: ["glide", "ribbon", 45, 38, 1.19],
  livada: ["rise", "pollen", 41, 43, 0.95],
  cununi: ["still", "rays", 47, 20, 0.85],
  inger: ["still", "feather", 48, 34, 1.29],
  cristelnita: ["settle", "drops", 46, 58, 1.03],
  jubileu: ["lift", "leaves", 54, 29, -0.93],
  premii: ["rise", "glint", 52, 32, 1.35],
  recital: ["still", "stringsong", 54, 51, 1.15],
  far: ["tide", "gulls", 42, 26, -0.94],
  corset: ["tilt", "petals", 58, 29, -1.04],
  kintsugi: ["drift", "glimmer", 54, 53, 1.01],
  barza: ["lift", "feather", 55, 37, 1.04],
  magie: ["burst", "stars", 53, 39, 1.17],
  gol: ["rush", "clash", 48, 42, 0.82],
  plan: ["tilt", "blueprint", 48, 43, 0.91],
  brunch: ["still", "steam", 66, 29, 0.77],
  dovleac: ["rise", "moon", 57, 19, 0.79, "fireflies", 44, 54],
  paun: ["orbit", "facets", 54, 39, 1.09],
  expres: ["east", "smoke", 66, 39, -0.85],
  nuferi: ["tide", "petals", 35, 27, 0.87, "wake", 54, 54],
  riad: ["drift", "lanterns", 51, 48, 0.88],
  balena: ["bounce", "drops", 51, 28, 1.12],
  jurasic: ["swing", "tracks", 52, 55, 0.93],
  arcade: ["lift", "pixels", 50, 33, 0.94],
  gambit: ["tilt", "grid", 46, 58, 1.05],
  parfum: ["burst", "petals", 57, 32, -0.98],
  jazz: ["beat", "score", 49, 53, 1.13],
  stup: ["dolly", "bee", 47, 53, 1.06],
  vitraliu: ["glide", "shaft", 69, 15, -1.24],
  evantai: ["swing", "blossom", 46, 27, 0.97],
  polara: ["drift", "meteor", 51, 27, 1.18],
  instant: ["tilt", "flash", 54, 44, 1],
  carusel: ["orbit", "stars", 52, 49, 0.95],
  insula: ["dolly", "trail", 51, 47, 0.81],
  sprint: ["snap", "speed", 55, 53, 1.2],
  bal: ["west", "glimmer", 55, 64, 0.84],
  cina: ["dolly", "steam", 57, 53, 1.14],
  fluture: ["lift", "pollen", 48, 51, 1.27],
  amalfi: ["dolly", "petals", 25, 26, 0.93],
  perla: ["tide", "glint", 49, 53, 0.94],
  bujor: ["glide", "stitch", 48, 46, 1.08],
  vie: ["glide", "glint", 53, 48, 1.16],
  padure: ["glide", "fireflies", 51, 54, 0.91],
  cosmos: ["rush", "meteor", 49, 38, -0.88],
  ceai: ["swing", "steam", 62, 44, 0.71],
  cinema: ["tilt", "flicker", 72, 43, 0.79],
  disco: ["beat", "fireworks", 45, 27, 1.14],
  atelier: ["bounce", "paint", 50, 43, 1.19],
  herbar: ["still", "pollen", 27, 24, 0.76],
  prisma: ["snap", "current", 51, 52, 0.92],
  luna: ["rise", "stars", 59, 28, 1.03],
  confetti: ["rise", "streamers", 49, 35, 1.13],
  orbita: ["still", "atoms", 50, 45, 0.97],
  timp: ["tilt", "cogs", 52, 44, 1.05],
  vinil: ["beat", "mirrorball", 53, 42, 1.13],
  solar: ["lift", "rays", 50, 32, 0.97],
  catifea: ["descend", "spot", 49, 51, 1.27],
  zbor: ["rush", "planes", 52, 36, 1.06],
  nocturne: ["still", "stars", 50, 40, 0.87],
  garden: ["drift", "sprout", 48, 65, 0.91],
  editorial: ["snap", "frames", 51, 45, 1.04],
  minimal: ["still", "hairline", 48, 49, 0.84],
  classic: ["tilt", "ribbon", 50, 51, 0.96],
};

export function sceneDirection(id: string): Direction {
  return Object.hasOwn(directions, id)
    ? directions[id as Template]
    : directions.classic;
}
