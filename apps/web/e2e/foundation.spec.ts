import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { randomUUID } from "node:crypto";

const secret = "Playwright example-2026 passphrase";
const temporaryEmail = () => `review+${randomUUID()}@example.com`;

async function register(page: Page, email: string, name: string) {
  await page.goto("/pt-BR/register");
  await page.getByLabel("Nome", { exact: true }).fill(name);
  await page.getByLabel("E-mail", { exact: true }).fill(email);
  await page.getByLabel("Senha", { exact: true }).fill(secret);
  await page.getByRole("button", { name: "Criar conta" }).click();
  await expect(page).toHaveURL(/\/pt-BR\/workspace$/);
}

test("desktop account journey, persistence, and route protection", async ({ page }) => {
  const email = temporaryEmail();
  await page.goto("/");
  await expect(page).toHaveURL(/\/pt-BR$/);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Descubra o que vale a pena construir.");
  await page.getByRole("link", { name: "Ver em inglês" }).click();
  await expect(page.locator("html")).toHaveAttribute("lang", "en");
  await page.goto("/");
  await expect(page).toHaveURL(/\/en$/);
  await page.goto("/pt-BR/workspace/settings");
  await expect(page).toHaveURL(/\/pt-BR\/login$/);
  await register(page, email, "Ana Ribeiro");
  await expect(page.getByRole("heading", { name: "Seu radar está em branco" })).toBeVisible();
  await page.getByRole("navigation").getByRole("link", { name: "Configurações" }).click();
  await expect(page).toHaveURL(/\/workspace\/settings$/);

  const profile = page.getByRole("region", { name: "Perfil" });
  await profile.getByLabel("Nome").fill("Ana Costa");
  await profile.getByRole("button", { name: "Salvar alterações" }).click();
  await expect(profile.getByRole("status")).toHaveText("Alterações salvas.");

  const preferences = page.getByRole("region", { name: "Preferências" });
  await preferences.getByLabel("Idioma").selectOption("en");
  await preferences.getByLabel("Escuro").check();
  await preferences.getByRole("button", { name: "Salvar alterações" }).click();
  await expect(page).toHaveURL(/\/en\/workspace\/settings$/);
  await expect(page.locator("html")).toHaveAttribute("lang", "en");
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await page.reload();
  await expect(page.getByLabel("Dark", { exact: true })).toBeChecked();
  await expect(page.getByLabel("Name", { exact: true })).toHaveValue("Ana Costa");

  await page.getByRole("button", { name: "Log out" }).click();
  await expect(page).toHaveURL(/\/en\/login$/);
  await page.goto("/en/workspace");
  await expect(page).toHaveURL(/\/en\/login$/);
  await page.getByLabel("Email", { exact: true }).fill(email);
  await page.getByLabel("Password", { exact: true }).fill(secret);
  await page.getByRole("button", { name: "Log in" }).click();
  await expect(page.getByRole("heading", { name: "Hello, Ana Costa." })).toBeVisible();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
});

test("localized form validation, loading and real API credential errors", async ({ page }) => {
  await page.goto("/en/login");
  await page.getByRole("button", { name: "Log in" }).click();
  await expect(page.getByRole("main").getByRole("alert")).toHaveText("Check the fields and try again.");
  await expect(page.getByLabel("Email", { exact: true })).toBeFocused();
  await page.getByLabel("Email", { exact: true }).fill(temporaryEmail());
  await page.getByLabel("Password", { exact: true }).fill("wrong password");

  let release!: () => void;
  const hold = new Promise<void>((resolve) => { release = resolve; });
  await page.route("**/api/auth/login", async (route) => {
    await hold;
    await route.continue();
  });
  await page.getByRole("button", { name: "Log in" }).click();
  try {
    await expect(page.getByRole("button", { name: "Please wait…" })).toBeDisabled();
  } finally {
    release();
  }
  await expect(page.getByRole("main").getByRole("alert")).toHaveText("Incorrect email or password.");
});

test("mobile account journey and keyboard focus", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/pt-BR");
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Ir para o conteúdo" })).toBeFocused();
  await page.getByRole("combobox", { name: "Tema" }).selectOption("dark");
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await page.reload();
  await expect(page.getByRole("combobox", { name: "Tema" })).toHaveValue("dark");
  await register(page, temporaryEmail(), "Marina Lopes");
  await expect(page.getByRole("heading", { name: "Olá, Marina Lopes." })).toBeVisible();
  await page.getByRole("navigation").getByRole("link", { name: "Configurações" }).click();
  await expect(page.getByRole("heading", { name: "Configurações", exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Sair", exact: true }).click();
  await expect(page).toHaveURL(/\/login$/);
});

test("theme cascade, responsive routes, accessibility and review captures", async ({ page }) => {
  const capture = process.env.EIRADAR_SCREENSHOTS;
  async function snapshot(name: string, fullPage = false) {
    if (capture) {
      await page.evaluate(() => document.fonts.ready.then(() => undefined));
      await page.screenshot({ path: `${capture}/${name}.png`, fullPage, animations: "disabled" });
    }
  }
  async function theme(value: "light" | "dark") {
    await page.context().addCookies([{
      name: "eiradar_theme", value,
      url: new URL("/", page.url()).href,
    }]);
    await page.reload();
    await expect(page.locator("html")).toHaveCSS("color-scheme", value);
  }
  async function accessibility() {
    const result = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa"]).analyze();
    expect(result.violations.map(({ id, nodes }) => ({ id, nodes: nodes.map((node) => node.target) }))).toEqual([]);
  }
  async function widths(route: string) {
    await page.goto(route);
    for (const viewport of [
      { width: 1440, height: 900 }, { width: 1280, height: 800 }, { width: 768, height: 1024 },
      { width: 390, height: 844 }, { width: 360, height: 800 },
    ]) {
      await page.setViewportSize(viewport);
      await expect(page.getByRole("main")).toBeVisible();
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
      expect(overflow, `${route} at ${viewport.width}`).toBe(false);
    }
    await page.setViewportSize({ width: 1440, height: 900 });
  }

  await page.goto("/pt-BR");
  await page.emulateMedia({ colorScheme: "dark" });
  await expect(page.locator("html")).toHaveCSS("color-scheme", "dark");
  await page.emulateMedia({ colorScheme: "light" });
  await expect(page.locator("html")).toHaveCSS("color-scheme", "light");
  for (const appearance of ["light", "dark"] as const) {
    await theme(appearance);
    for (const route of ["/pt-BR", "/pt-BR/login", "/pt-BR/register"]) await widths(route);
    await page.goto("/pt-BR");
    await accessibility();
    await snapshot(`publica-desktop-${appearance}`, true);
  }
  await theme("light");
  await page.setViewportSize({ width: 390, height: 844 });
  await snapshot("publica-mobile", true);
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/pt-BR/login");
  await accessibility();
  await snapshot("login");
  await page.goto("/pt-BR/register");
  await accessibility();
  await snapshot("cadastro");
  await register(page, temporaryEmail(), "Camila Duarte");

  for (const appearance of ["light", "dark"] as const) {
    await theme(appearance);
    for (const route of ["/pt-BR/workspace", "/pt-BR/workspace/settings"]) await widths(route);
    await accessibility();
    await snapshot(`configuracoes-${appearance}`, true);
  }
  await page.goto("/pt-BR/workspace");
  await theme("light");
  await accessibility();
  await snapshot("workspace-desktop");
  await page.setViewportSize({ width: 390, height: 844 });
  await snapshot("workspace-mobile");
});
