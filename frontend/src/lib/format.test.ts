import { describe, expect, it } from "vitest";
import { compareCodes, compareValues, formatEurosShort, formatNaf } from "./format";

describe("formatEurosShort", () => {
  it.each([
    [0, "0 €"], [950, "950 €"], [12345, "12,3 k€"], [-2500, "−2,5 k€"], [1500000, "1,5 M€"],
  ])("%d → %s", (euros, text) => expect(formatEurosShort(euros)).toBe(text));
});

describe("formatNaf", () => {
  it("ajoute le point du code officiel", () => {
    expect(formatNaf("6820B")).toBe("68.20B");
    expect(formatNaf(null)).toBe("");
  });
});

describe("compareCodes", () => {
  it("range les comptes dans l'ordre du plan, pas en nombres", () => {
    const codes = ["703", "411000", "40109", "4011", "401", "606"];
    expect([...codes].sort(compareCodes)).toEqual(["401", "40109", "4011", "411000", "606", "703"]);
    expect(compareValues("703", "40109")).toBeLessThan(0); // ordre naturel : la raison de compareCodes
  });
});
