import { describe, expect, it } from "vitest";
import { validEmail, validName, validPassword } from "./forms";
import { accountDate, isLocale, isTheme, messages } from "./i18n";

describe("account data entry", () => {
  it("accepts valid input and rejects blank names and malformed addresses", () => {
    expect(validEmail("ana+contato@example.com")).toBe(true);
    expect(validEmail("ana @example.com")).toBe(false);
    expect(validEmail("ana@example")).toBe(false);
    expect(validName("  Ana Silva ")).toBe(true);
    expect(validName(" ")).toBe(false);
    expect(validName("a".repeat(101))).toBe(false);
  });

  it("matches the API password limits by Unicode code point", () => {
    expect(validPassword("abcdefghijk")).toBe(false);
    expect(validPassword("abcdefghijk🔒")).toBe(true);
    expect(validPassword("x".repeat(129))).toBe(false);
    expect(validPassword("x", 1)).toBe(true);
  });
});

describe("locale and theme", () => {
  it("only accepts supported preference values", () => {
    expect(isLocale("pt-BR")).toBe(true);
    expect(isLocale("pt")).toBe(false);
    expect(isTheme("system")).toBe(true);
    expect(isTheme("sepia")).toBe(false);
  });

  it("keeps the same translation keys and formats dates consistently in UTC", () => {
    expect(Object.keys(messages.en).sort()).toEqual(Object.keys(messages["pt-BR"]).sort());
    expect(accountDate("2026-02-02T23:00:00-03:00", "pt-BR")).toBe("3 de fevereiro de 2026");
    expect(accountDate("2026-02-02T23:00:00-03:00", "en")).toBe("February 3, 2026");
  });
});
