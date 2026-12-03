import { DisabilityCategory, DisabilityEntry } from "../../types/api";

import imgFisica from "../../assets/pictograms/pcd/deficiencia-fisica.png";
import imgVisualCegueira from "../../assets/pictograms/pcd/deficiencia-visual-cegueira.png";
import imgVisualBaixaVisao from "../../assets/pictograms/pcd/deficiencia-visual-baixa-visao.png";
import imgVisualMonocular from "../../assets/pictograms/pcd/deficiencia-visual-monocular.png";
import imgSurdez from "../../assets/pictograms/pcd/deficiencia-auditiva-surdez.png";
import imgIntelectual from "../../assets/pictograms/pcd/deficiencia-intelectual.png";
import imgTea from "../../assets/pictograms/pcd/transtorno-espectro-autista.png";
import imgSuperdotacao from "../../assets/pictograms/pcd/altas-habilidades-superdotacao.png";
import imgMultipla from "../../assets/pictograms/pcd/deficiencia-multipla.png";
import imgSurdocegueira from "../../assets/pictograms/pcd/surdocegueira.png";

export interface PcdPictogramAsset {
  src: string;
  assetKey: string;
  standardLabel: string;
}

export const PCD_PICTOGRAM_ASSETS = {
  "deficiencia-fisica": imgFisica,
  "deficiencia-visual-cegueira": imgVisualCegueira,
  "deficiencia-visual-baixa-visao": imgVisualBaixaVisao,
  "deficiencia-visual-monocular": imgVisualMonocular,
  "deficiencia-auditiva-surdez": imgSurdez,
  "deficiencia-intelectual": imgIntelectual,
  "transtorno-espectro-autista": imgTea,
  "altas-habilidades-superdotacao": imgSuperdotacao,
  "deficiencia-multipla": imgMultipla,
  surdocegueira: imgSurdocegueira,
} as const;

export type PcdAssetKey = keyof typeof PCD_PICTOGRAM_ASSETS;

export function resolvePcdPictogramAsset(entry: DisabilityEntry): PcdPictogramAsset {
  const category: DisabilityCategory = entry.category;
  const sub = (entry.suboption || "").toUpperCase();

  switch (category) {
    case "FISICA":
      return {
        src: imgFisica,
        assetKey: "deficiencia-fisica",
        standardLabel: "Símbolo Internacional de Acesso / Deficiência Física (SIA)",
      };

    case "VISUAL":
      if (sub === "CEGUEIRA") {
        return {
          src: imgVisualCegueira,
          assetKey: "deficiencia-visual-cegueira",
          standardLabel: "Símbolo Internacional de Deficiência Visual — Cegueira",
        };
      }
      if (sub === "VISAO_MONOCULAR") {
        return {
          src: imgVisualMonocular,
          assetKey: "deficiencia-visual-monocular",
          standardLabel: "Símbolo de Deficiência Visual — Visão Monocular",
        };
      }
      return {
        src: imgVisualBaixaVisao,
        assetKey: "deficiencia-visual-baixa-visao",
        standardLabel: "Símbolo Internacional de Deficiência Visual — Baixa Visão",
      };

    case "SURDEZ":
      return {
        src: imgSurdez,
        assetKey: "deficiencia-auditiva-surdez",
        standardLabel: "Símbolo Internacional de Deficiência Auditiva / Surdez",
      };

    case "INTELECTUAL":
      return {
        src: imgIntelectual,
        assetKey: "deficiencia-intelectual",
        standardLabel: "Símbolo de Deficiência Intelectual / Acessibilidade Cognitiva",
      };

    case "TEA":
      return {
        src: imgTea,
        assetKey: "transtorno-espectro-autista",
        standardLabel: "Símbolo do Transtorno do Espectro Autista (TEA)",
      };

    case "SUPERDOTACAO":
      return {
        src: imgSuperdotacao,
        assetKey: "altas-habilidades-superdotacao",
        standardLabel: "Símbolo de Altas Habilidades / Superdotação",
      };

    case "SURDOCEGUEIRA":
      return {
        src: imgSurdocegueira,
        assetKey: "surdocegueira",
        standardLabel: "Símbolo Internacional de Surdocegueira",
      };

    case "DEFICIENCIA_MULTIPLA":
      return {
        src: imgMultipla,
        assetKey: "deficiencia-multipla",
        standardLabel: "Símbolo de Deficiência Múltipla",
      };

    case "OUTRAS":
    default:
      return {
        src: imgMultipla,
        assetKey: "deficiencia-multipla",
        standardLabel: "Símbolo Universal de Acessibilidade / Deficiência Múltipla",
      };
  }
}
