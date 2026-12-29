import {
  invitationTextures,
  type InvitationTexture,
} from "@weddingos/contracts";

export type Material = Exclude<InvitationTexture, "paper">;

export const textureNames = {
  paper: "Asortată modelului",
  smooth: "Netedă, fără textură",
  cotton: "Bumbac presat",
  laid: "Hârtie vărgată",
  kraft: "Kraft natural",
  petal: "Hârtie cu petale",
  linen: "In țesut",
  silk: "Mătase",
  velvet: "Catifea",
  brocade: "Brocart",
  denim: "Denim",
  tweed: "Stofă în spic",
  gingham: "Pânză în carouri",
  leather: "Piele granulată",
  cork: "Plută",
  oak: "Stejar",
  bamboo: "Bambus",
  marble: "Marmură",
  pearl: "Sidef",
  glass: "Sticlă mată",
  slate: "Ardezie",
  metal: "Metal periat",
  carbon: "Fibră de carbon",
  confetti: "Confeti",
  foil: "Foiță de aur",
  blueprint: "Hârtie milimetrică",
  terra: "Teracotă",
  canvas: "Pânză de pictură",
  scales: "Solzi irizați",
  lace: "Dantelă",
} satisfies Record<InvitationTexture, string>;

export function readTexture(value: unknown): InvitationTexture {
  return invitationTextures.find((t) => t === value) ?? "paper";
}
