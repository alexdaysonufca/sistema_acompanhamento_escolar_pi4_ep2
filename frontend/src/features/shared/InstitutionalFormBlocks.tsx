import React from "react";
import { Download, FileText, Trash2, Upload } from "lucide-react";
import { tracesApi } from "../../services/api";
import {
  AccessibilityResourceEntry,
  AccessibilityResourceType,
  AddressData,
  DisabilityCategory,
  DisabilityEntry,
  MedicalReportItem,
  MedicalReportUploadPayload,
  MobilityAidEntry,
  MobilityAidType,
} from "../../types/api";
import {
  ACCESSIBILITY_LABELS,
  DISABILITY_LABELS,
  HEARING_LABELS,
  MOBILITY_LABELS,
  VISUAL_LABELS,
  formatCepMask,
  readFileAsUploadPayload,
} from "./formatLabels";
import { ConfirmDialog } from "./ConfirmDialog";

export function inputClass(highContrast: boolean, hasError: boolean = false): string {
  if (hasError) {
    return `w-full px-3 py-2 min-h-[44px] rounded-lg border text-sm focus:outline-none focus:ring-2 focus:ring-red-400 transition-colors ${
      highContrast
        ? "bg-black border-red-400 text-red-200 placeholder-red-400/70"
        : "bg-red-50/40 border-red-500 text-[#1A2332] placeholder-slate-400"
    }`;
  }
  return `w-full px-3 py-2 min-h-[44px] rounded-lg border text-sm focus:outline-none focus:ring-2 focus:ring-yellow-400 transition-colors ${
    highContrast
      ? "bg-black border-yellow-400 text-yellow-200 placeholder-yellow-500/70"
      : "bg-white border-slate-300 text-[#1A2332] placeholder-slate-400"
  }`;
}

export function cardClass(highContrast: boolean): string {
  return `rounded-xl border p-4 sm:p-5 shadow-sm ${
    highContrast
      ? "bg-zinc-950 border-yellow-400/70 text-yellow-200"
      : "bg-white border-slate-200 text-[#1A2332]"
  }`;
}

// ─── Bloco Compartilhado: Endereço Residencial ────────────────────────────────

export function AddressFormBlock({
  idPrefix,
  sectionId,
  sectionNumber,
  address,
  states,
  highContrast,
  fieldErrors = {},
  onChange,
}: {
  idPrefix: string;
  sectionId?: string;
  sectionNumber?: number;
  address: AddressData;
  states: string[];
  highContrast: boolean;
  fieldErrors?: Record<string, string>;
  onChange: (next: AddressData) => void;
}) {
  const ufList = states.length > 0 ? states : ["CE", "SP", "RJ", "MG", "BA", "PE"];

  const update = (field: keyof AddressData, value: string) => {
    onChange({ ...address, [field]: value });
  };

  const errMsg = (field: keyof AddressData) => fieldErrors[`address.${field}`];
  const errId = (field: keyof AddressData) => `${idPrefix}-err-${field}`;
  const titlePrefix = sectionNumber ? `${sectionNumber}. ` : "";

  return (
    <fieldset id={sectionId} className={`${cardClass(highContrast)} scroll-mt-36`}>
      <legend className="px-2 text-sm font-bold tracking-tight">
        {titlePrefix}Endereço Residencial Completo
      </legend>
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 mt-2">
        <div className="sm:col-span-2">
          <label htmlFor={`${idPrefix}-street`} className="block text-xs font-semibold mb-1">
            Rua / Logradouro *
          </label>
          <input
            id={`${idPrefix}-street`}
            name={`${idPrefix}_street`}
            type="text"
            autoComplete="street-address"
            value={address.street}
            onChange={(e) => update("street", e.target.value)}
            placeholder="Ex.: Rua São Pedro"
            aria-invalid={Boolean(errMsg("street"))}
            aria-describedby={errMsg("street") ? errId("street") : undefined}
            className={inputClass(highContrast, Boolean(errMsg("street")))}
            required
          />
          {errMsg("street") && (
            <p id={errId("street")} className="mt-1 text-[11px] text-red-700 font-medium">
              {errMsg("street")}
            </p>
          )}
        </div>

        <div>
          <label htmlFor={`${idPrefix}-number`} className="block text-xs font-semibold mb-1">
            Número *
          </label>
          <input
            id={`${idPrefix}-number`}
            name={`${idPrefix}_number`}
            type="text"
            autoComplete="off"
            value={address.number}
            onChange={(e) => update("number", e.target.value)}
            placeholder="Ex.: 102 ou S/N"
            aria-invalid={Boolean(errMsg("number"))}
            aria-describedby={errMsg("number") ? errId("number") : undefined}
            className={inputClass(highContrast, Boolean(errMsg("number")))}
            required
          />
          {errMsg("number") && (
            <p id={errId("number")} className="mt-1 text-[11px] text-red-700 font-medium">
              {errMsg("number")}
            </p>
          )}
        </div>

        <div>
          <label htmlFor={`${idPrefix}-cep`} className="block text-xs font-semibold mb-1">
            CEP (8 dígitos) *
          </label>
          <input
            id={`${idPrefix}-cep`}
            name={`${idPrefix}_cep`}
            type="text"
            inputMode="numeric"
            autoComplete="postal-code"
            maxLength={9}
            value={address.cep}
            onChange={(e) => update("cep", formatCepMask(e.target.value))}
            placeholder="Ex.: 63010-000"
            aria-invalid={Boolean(errMsg("cep"))}
            aria-describedby={errMsg("cep") ? errId("cep") : undefined}
            className={inputClass(highContrast, Boolean(errMsg("cep")))}
            required
          />
          {errMsg("cep") && (
            <p id={errId("cep")} className="mt-1 text-[11px] text-red-700 font-medium">
              {errMsg("cep")}
            </p>
          )}
        </div>

        <div>
          <label htmlFor={`${idPrefix}-neighborhood`} className="block text-xs font-semibold mb-1">
            Bairro *
          </label>
          <input
            id={`${idPrefix}-neighborhood`}
            name={`${idPrefix}_neighborhood`}
            type="text"
            autoComplete="address-level3"
            value={address.neighborhood}
            onChange={(e) => update("neighborhood", e.target.value)}
            placeholder="Ex.: Centro"
            aria-invalid={Boolean(errMsg("neighborhood"))}
            aria-describedby={errMsg("neighborhood") ? errId("neighborhood") : undefined}
            className={inputClass(highContrast, Boolean(errMsg("neighborhood")))}
            required
          />
          {errMsg("neighborhood") && (
            <p id={errId("neighborhood")} className="mt-1 text-[11px] text-red-700 font-medium">
              {errMsg("neighborhood")}
            </p>
          )}
        </div>

        <div>
          <label htmlFor={`${idPrefix}-city`} className="block text-xs font-semibold mb-1">
            Cidade *
          </label>
          <input
            id={`${idPrefix}-city`}
            name={`${idPrefix}_city`}
            type="text"
            autoComplete="address-level2"
            value={address.city}
            onChange={(e) => update("city", e.target.value)}
            placeholder="Ex.: Juazeiro do Norte"
            aria-invalid={Boolean(errMsg("city"))}
            aria-describedby={errMsg("city") ? errId("city") : undefined}
            className={inputClass(highContrast, Boolean(errMsg("city")))}
            required
          />
          {errMsg("city") && (
            <p id={errId("city")} className="mt-1 text-[11px] text-red-700 font-medium">
              {errMsg("city")}
            </p>
          )}
        </div>

        <div>
          <label htmlFor={`${idPrefix}-state`} className="block text-xs font-semibold mb-1">
            Estado (UF) *
          </label>
          <select
            id={`${idPrefix}-state`}
            name={`${idPrefix}_state`}
            autoComplete="address-level1"
            value={address.state}
            onChange={(e) => update("state", e.target.value)}
            aria-invalid={Boolean(errMsg("state"))}
            aria-describedby={errMsg("state") ? errId("state") : undefined}
            className={inputClass(highContrast, Boolean(errMsg("state")))}
            required
          >
            {ufList.map((uf) => (
              <option key={uf} value={uf}>
                {uf}
              </option>
            ))}
          </select>
          {errMsg("state") && (
            <p id={errId("state")} className="mt-1 text-[11px] text-red-700 font-medium">
              {errMsg("state")}
            </p>
          )}
        </div>

        <div>
          <label htmlFor={`${idPrefix}-complement`} className="block text-xs font-semibold mb-1">
            Complemento
          </label>
          <input
            id={`${idPrefix}-complement`}
            name={`${idPrefix}_complement`}
            type="text"
            autoComplete="address-line2"
            value={address.complement ?? ""}
            onChange={(e) => update("complement", e.target.value)}
            placeholder="Ex.: Apto 12, Bloco B"
            aria-invalid={Boolean(errMsg("complement"))}
            aria-describedby={errMsg("complement") ? errId("complement") : undefined}
            className={inputClass(highContrast, Boolean(errMsg("complement")))}
          />
          {errMsg("complement") && (
            <p id={errId("complement")} className="mt-1 text-[11px] text-red-700 font-medium">
              {errMsg("complement")}
            </p>
          )}
        </div>
      </div>
    </fieldset>
  );
}

// ─── Bloco Compartilhado: Deficiências, Locomoção e Acessibilidade ───────────

export function InclusiveProfileBlock({
  idPrefix,
  sectionIds,
  sectionNumbers,
  disabilities,
  mobilityAids,
  accessibilityResources,
  highContrast,
  onChangeDisabilities,
  onChangeMobility,
  onChangeAccessibility,
}: {
  idPrefix: string;
  sectionIds?: [string, string, string];
  sectionNumbers?: [number, number, number];
  disabilities: DisabilityEntry[];
  mobilityAids: MobilityAidEntry[];
  accessibilityResources: AccessibilityResourceEntry[];
  highContrast: boolean;
  onChangeDisabilities: (next: DisabilityEntry[]) => void;
  onChangeMobility: (next: MobilityAidEntry[]) => void;
  onChangeAccessibility: (next: AccessibilityResourceEntry[]) => void;
}) {
  const cls = inputClass(highContrast);
  const categories = Object.keys(DISABILITY_LABELS) as DisabilityCategory[];
  const mobilityTypes = Object.keys(MOBILITY_LABELS) as MobilityAidType[];
  const accessTypes = Object.keys(ACCESSIBILITY_LABELS) as AccessibilityResourceType[];

  const toggleDisability = (cat: DisabilityCategory, checked: boolean) => {
    if (!checked) {
      onChangeDisabilities(disabilities.filter((d) => d.category !== cat));
      return;
    }
    const base: DisabilityEntry = {
      category: cat,
      suboption:
        cat === "VISUAL" ? "BAIXA_VISAO" : cat === "SURDEZ" ? "BILATERAL" : null,
      details: null,
    };
    onChangeDisabilities([...disabilities, base]);
  };

  const updateDisability = (cat: DisabilityCategory, patch: Partial<DisabilityEntry>) => {
    onChangeDisabilities(
      disabilities.map((d) => (d.category === cat ? { ...d, ...patch } : d))
    );
  };

  const toggleMobility = (aid: MobilityAidType, checked: boolean) => {
    if (!checked) {
      onChangeMobility(mobilityAids.filter((m) => m.aid_type !== aid));
      return;
    }
    onChangeMobility([...mobilityAids, { aid_type: aid, limb_location: null }]);
  };

  const updateMobilityLimb = (aid: MobilityAidType, limb: string) => {
    onChangeMobility(
      mobilityAids.map((m) => (m.aid_type === aid ? { ...m, limb_location: limb } : m))
    );
  };

  const toggleAccess = (res: AccessibilityResourceType, checked: boolean) => {
    if (!checked) {
      onChangeAccessibility(accessibilityResources.filter((a) => a.resource_type !== res));
      return;
    }
    onChangeAccessibility([...accessibilityResources, { resource_type: res, details: null }]);
  };

  const updateAccessDetails = (res: AccessibilityResourceType, details: string) => {
    onChangeAccessibility(
      accessibilityResources.map((a) =>
        a.resource_type === res ? { ...a, details } : a
      )
    );
  };

  return (
    <div className="space-y-4">
      {/* Condição de Deficiência (Múltipla Escolha) */}
      <fieldset id={sectionIds?.[0]} className={`${cardClass(highContrast)} scroll-mt-36`}>
        <legend className="px-2 text-sm font-bold tracking-tight">
          {sectionNumbers ? `${sectionNumbers[0]}. ` : ""}
          Condição de Deficiência (permite múltipla seleção)
        </legend>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 mt-2 items-start">
          {categories.map((cat) => {
            const selected = disabilities.find((d) => d.category === cat);
            const checkboxId = `${idPrefix}-chk-dis-${cat}`;
            return (
              <div
                key={cat}
                className={`p-3 rounded-lg border ${
                  selected
                    ? highContrast
                      ? "border-yellow-400 bg-yellow-400/10"
                      : "border-[#1B4F8A] bg-blue-50/70"
                    : highContrast
                    ? "border-yellow-500/30"
                    : "border-slate-200"
                }`}
              >
                <label
                  htmlFor={checkboxId}
                  className="flex items-center gap-2.5 cursor-pointer text-sm font-medium min-h-[36px]"
                >
                  <input
                    id={checkboxId}
                    name={`${idPrefix}_dis_${cat}`}
                    type="checkbox"
                    checked={Boolean(selected)}
                    onChange={(e) => toggleDisability(cat, e.target.checked)}
                    className="w-4 h-4 accent-[#1B4F8A]"
                  />
                  <span>{DISABILITY_LABELS[cat]}</span>
                </label>

                {selected && cat === "FISICA" && (
                  <div className="mt-2">
                    <label
                      htmlFor={`${idPrefix}-dis-fisica`}
                      className="block text-xs font-semibold mb-1"
                    >
                      Especificar qual tipo de deficiência física *
                    </label>
                    <input
                      id={`${idPrefix}-dis-fisica`}
                      name={`${idPrefix}_dis_fisica_details`}
                      type="text"
                      value={selected.details ?? ""}
                      onChange={(e) => updateDisability(cat, { details: e.target.value })}
                      placeholder="Ex.: Paraparesia, hemiplegia..."
                      className={cls}
                      required
                    />
                  </div>
                )}

                {selected && cat === "VISUAL" && (
                  <div className="mt-2">
                    <label
                      htmlFor={`${idPrefix}-dis-visual`}
                      className="block text-xs font-semibold mb-1"
                    >
                      Especificar condição visual *
                    </label>
                    <select
                      id={`${idPrefix}-dis-visual`}
                      name={`${idPrefix}_dis_visual_sub`}
                      value={selected.suboption ?? "BAIXA_VISAO"}
                      onChange={(e) => updateDisability(cat, { suboption: e.target.value })}
                      className={cls}
                    >
                      {Object.entries(VISUAL_LABELS).map(([k, lbl]) => (
                        <option key={k} value={k}>
                          {lbl}
                        </option>
                      ))}
                    </select>
                  </div>
                )}

                {selected && cat === "SURDEZ" && (
                  <div className="mt-2">
                    <label
                      htmlFor={`${idPrefix}-dis-surdez`}
                      className="block text-xs font-semibold mb-1"
                    >
                      Lateralidade da perda auditiva *
                    </label>
                    <select
                      id={`${idPrefix}-dis-surdez`}
                      name={`${idPrefix}_dis_surdez_sub`}
                      value={selected.suboption ?? "BILATERAL"}
                      onChange={(e) => updateDisability(cat, { suboption: e.target.value })}
                      className={cls}
                    >
                      {Object.entries(HEARING_LABELS).map(([k, lbl]) => (
                        <option key={k} value={k}>
                          {lbl}
                        </option>
                      ))}
                    </select>
                  </div>
                )}

                {selected && cat === "OUTRAS" && (
                  <div className="mt-2">
                    <label
                      htmlFor={`${idPrefix}-dis-outras`}
                      className="block text-xs font-semibold mb-1"
                    >
                      Especificar outra condição *
                    </label>
                    <input
                      id={`${idPrefix}-dis-outras`}
                      name={`${idPrefix}_dis_outras_details`}
                      type="text"
                      value={selected.details ?? ""}
                      onChange={(e) => updateDisability(cat, { details: e.target.value })}
                      placeholder="Descreva a condição"
                      className={cls}
                      required
                    />
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </fieldset>

      {/* Uso de Cadeira de Rodas, Muleta, Andador, Órtese e Prótese */}
      <fieldset id={sectionIds?.[1]} className={`${cardClass(highContrast)} scroll-mt-36`}>
        <legend className="px-2 text-sm font-bold tracking-tight">
          {sectionNumbers ? `${sectionNumbers[1]}. ` : ""}
          Tecnologias de Locomoção, Órteses e Próteses
        </legend>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 mt-2 items-start">
          {mobilityTypes.map((aid) => {
            const selected = mobilityAids.find((m) => m.aid_type === aid);
            const needsLimb = aid === "ORTESE" || aid === "PROTESE";
            const checkboxId = `${idPrefix}-chk-mob-${aid}`;
            return (
              <div
                key={aid}
                className={`p-3 rounded-lg border ${
                  selected
                    ? highContrast
                      ? "border-yellow-400 bg-yellow-400/10"
                      : "border-[#1B4F8A] bg-blue-50/70"
                    : highContrast
                    ? "border-yellow-500/30"
                    : "border-slate-200"
                }`}
              >
                <label
                  htmlFor={checkboxId}
                  className="flex items-center gap-2.5 cursor-pointer text-sm font-medium min-h-[36px]"
                >
                  <input
                    id={checkboxId}
                    name={`${idPrefix}_mob_${aid}`}
                    type="checkbox"
                    checked={Boolean(selected)}
                    onChange={(e) => toggleMobility(aid, e.target.checked)}
                    className="w-4 h-4 accent-[#1B4F8A]"
                  />
                  <span>{MOBILITY_LABELS[aid]}</span>
                </label>

                {selected && needsLimb && (
                  <div className="mt-2">
                    <label
                      htmlFor={`${idPrefix}-mob-${aid}`}
                      className="block text-xs font-semibold mb-1"
                    >
                      Em qual membro? *
                    </label>
                    <input
                      id={`${idPrefix}-mob-${aid}`}
                      name={`${idPrefix}_mob_${aid}_limb`}
                      type="text"
                      value={selected.limb_location ?? ""}
                      onChange={(e) => updateMobilityLimb(aid, e.target.value)}
                      placeholder="Ex.: Membro inferior direito"
                      className={cls}
                      required
                    />
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </fieldset>

      {/* Recursos de Acessibilidade Necessários */}
      <fieldset id={sectionIds?.[2]} className={`${cardClass(highContrast)} scroll-mt-36`}>
        <legend className="px-2 text-sm font-bold tracking-tight">
          {sectionNumbers ? `${sectionNumbers[2]}. ` : ""}
          Recursos de Acessibilidade Necessários
        </legend>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 mt-2 items-start">
          {accessTypes.map((res) => {
            const selected = accessibilityResources.find((a) => a.resource_type === res);
            const checkboxId = `${idPrefix}-chk-acc-${res}`;
            return (
              <div
                key={res}
                className={`p-3 rounded-lg border ${
                  selected
                    ? highContrast
                      ? "border-yellow-400 bg-yellow-400/10"
                      : "border-[#1B4F8A] bg-blue-50/70"
                    : highContrast
                    ? "border-yellow-500/30"
                    : "border-slate-200"
                }`}
              >
                <label
                  htmlFor={checkboxId}
                  className="flex items-center gap-2.5 cursor-pointer text-sm font-medium min-h-[36px]"
                >
                  <input
                    id={checkboxId}
                    name={`${idPrefix}_acc_${res}`}
                    type="checkbox"
                    checked={Boolean(selected)}
                    onChange={(e) => toggleAccess(res, e.target.checked)}
                    className="w-4 h-4 accent-[#1B4F8A]"
                  />
                  <span>{ACCESSIBILITY_LABELS[res]}</span>
                </label>

                {selected && res === "OUTROS" && (
                  <div className="mt-2">
                    <label
                      htmlFor={`${idPrefix}-acc-outros`}
                      className="block text-xs font-semibold mb-1"
                    >
                      Especificar recurso *
                    </label>
                    <input
                      id={`${idPrefix}-acc-outros`}
                      name={`${idPrefix}_acc_outros_details`}
                      type="text"
                      value={selected.details ?? ""}
                      onChange={(e) => updateAccessDetails(res, e.target.value)}
                      placeholder="Descreva o recurso necessário"
                      className={cls}
                      required
                    />
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </fieldset>
    </div>
  );
}

// ─── Bloco Compartilhado: Laudo ou Atestado Médico Comprobatório ─────────────

export function MedicalReportManagerBlock({
  idPrefix,
  sectionId,
  sectionNumber,
  ownerKind,
  ownerId,
  existingReports,
  pendingUpload,
  highContrast,
  onSelectPendingUpload,
  onUploadImmediate,
  onDeleteExisting,
}: {
  idPrefix: string;
  sectionId?: string;
  sectionNumber?: number;
  ownerKind: "secretaria/students" | "rh/employees" | "aee/students";
  ownerId: number | null;
  existingReports: MedicalReportItem[];
  pendingUpload: MedicalReportUploadPayload | null;
  highContrast: boolean;
  onSelectPendingUpload: (payload: MedicalReportUploadPayload | null) => void;
  onUploadImmediate?: (payload: MedicalReportUploadPayload) => Promise<void>;
  onDeleteExisting?: (reportId: number) => Promise<void>;
}) {
  const [fileError, setFileError] = React.useState<string | null>(null);
  const [busy, setBusy] = React.useState(false);
  const [pendingDeleteReport, setPendingDeleteReport] = React.useState<MedicalReportItem | null>(
    null
  );

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    setFileError(null);
    const file = e.target.files?.[0];
    if (!file) return;

    try {
      const payload = await readFileAsUploadPayload(file);
      if (ownerId && onUploadImmediate) {
        setBusy(true);
        await onUploadImmediate(payload);
      } else {
        onSelectPendingUpload(payload);
      }
    } catch (err: any) {
      setFileError(err?.message || "Erro ao processar arquivo.");
    } finally {
      setBusy(false);
      e.target.value = "";
    }
  };

  const handleDownload = async (rep: MedicalReportItem) => {
    setFileError(null);
    setBusy(true);
    try {
      await tracesApi.downloadMedicalReport(ownerKind, rep.owner_id, rep.report_id, rep.file_name);
    } catch (err: any) {
      setFileError(err?.message || "Erro ao baixar laudo médico.");
    } finally {
      setBusy(false);
    }
  };

  const handleConfirmDelete = async () => {
    if (!onDeleteExisting || !pendingDeleteReport) return;
    const target = pendingDeleteReport;
    setPendingDeleteReport(null);
    setFileError(null);
    setBusy(true);
    try {
      await onDeleteExisting(target.report_id);
    } catch (err: any) {
      setFileError(err?.message || "Erro ao excluir laudo médico.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <fieldset id={sectionId} className={`${cardClass(highContrast)} scroll-mt-36`}>
      <legend className="px-2 text-sm font-bold tracking-tight">
        {sectionNumber ? `${sectionNumber}. ` : ""}
        Laudo ou Atestado Médico Comprobatório da Deficiência
      </legend>
      <p className="text-xs opacity-80 mb-3">
        Formatos aceitos: PDF, PNG ou JPEG (máx. 5 MB).{" "}
        {ownerId
          ? "O envio grava o documento imediatamente neste cadastro."
          : "O arquivo selecionado será anexado automaticamente ao concluir o cadastro."}
      </p>

      <div className="flex flex-wrap items-center gap-3">
        <label
          htmlFor={`${idPrefix}-medical-file`}
          className={`inline-flex items-center gap-2 px-4 py-2.5 min-h-[44px] rounded-lg font-semibold text-sm cursor-pointer focus-within:ring-2 focus-within:ring-yellow-400 transition-colors ${
            highContrast
              ? "bg-yellow-400 text-black hover:bg-yellow-300"
              : "bg-[#1B4F8A] text-white hover:bg-[#143B66]"
          }`}
        >
          <Upload size={16} aria-hidden />
          <span>{busy ? "Enviando laudo..." : "Selecionar Laudo / Atestado"}</span>
          <input
            id={`${idPrefix}-medical-file`}
            name={`${idPrefix}_medical_file`}
            type="file"
            accept=".pdf,.png,.jpg,.jpeg,application/pdf,image/png,image/jpeg"
            onChange={handleFileChange}
            disabled={busy}
            className="sr-only"
          />
        </label>

        {pendingUpload && !ownerId && (
          <div className="flex items-center gap-2 text-xs px-3 py-2 rounded-lg bg-emerald-50 text-emerald-900 border border-emerald-300">
            <FileText size={14} aria-hidden />
            <span className="font-medium">{pendingUpload.file_name}</span>
            <button
              type="button"
              onClick={() => onSelectPendingUpload(null)}
              aria-label="Remover laudo pendente"
              className="text-red-700 hover:underline font-bold ml-1"
            >
              Remover
            </button>
          </div>
        )}
      </div>

      {fileError && (
        <p role="alert" className="mt-2 text-xs font-semibold text-red-600">
          {fileError}
        </p>
      )}

      {existingReports.length > 0 && (
        <ul className="mt-4 space-y-2" aria-label="Laudos médicos anexados">
          {existingReports.map((rep) => (
            <li
              key={rep.report_id}
              className={`flex flex-wrap items-center justify-between gap-2 p-2.5 rounded-lg border text-xs ${
                highContrast ? "border-yellow-500/40" : "border-slate-200 bg-slate-50"
              }`}
            >
              <div className="flex items-center gap-2">
                <FileText size={15} aria-hidden />
                <span className="font-semibold">{rep.file_name}</span>
                <span className="opacity-70">
                  ({Math.max(1, Math.round(rep.file_size / 1024))} KB · {rep.mime_type})
                </span>
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => handleDownload(rep)}
                  className="inline-flex items-center gap-1 px-2.5 py-1.5 min-h-[36px] rounded bg-blue-100 text-blue-900 font-semibold hover:bg-blue-200 disabled:opacity-60"
                >
                  <Download size={13} aria-hidden />
                  Baixar
                </button>
                {onDeleteExisting && (
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => setPendingDeleteReport(rep)}
                    className="inline-flex items-center gap-1 px-2.5 py-1.5 min-h-[36px] rounded bg-red-100 text-red-800 font-semibold hover:bg-red-200 disabled:opacity-60"
                  >
                    <Trash2 size={13} aria-hidden />
                    Excluir
                  </button>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}

      <ConfirmDialog
        open={Boolean(pendingDeleteReport)}
        title="Excluir laudo médico"
        description={
          pendingDeleteReport
            ? `Confirmar exclusão do laudo "${pendingDeleteReport.file_name}"? Esta ação remove o arquivo permanentemente.`
            : ""
        }
        confirmLabel="Excluir laudo"
        cancelLabel="Cancelar"
        destructive
        onConfirm={handleConfirmDelete}
        onCancel={() => setPendingDeleteReport(null)}
      />
    </fieldset>
  );
}
