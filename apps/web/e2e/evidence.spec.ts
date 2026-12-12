import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import { randomUUID } from "node:crypto";

test("synthetic evaluation of the private evidence and import workflows", async ({ page, browser }) => {
  test.setTimeout(100_000);
  const title = "Dado sintético · Controle de estoque";
  const csvTitle = "Dado sintético · Verificação de entregas";
  const origin = "Pesquisa sintética de avaliação";
  const basis = "Conteúdo sintético próprio para avaliação";
  const capture = process.env.EIRADAR_SCREENSHOTS;
  const snapshot = async (name: string) => {
    if (capture) await page.screenshot({ path: `${capture}/evidence-${name}.png`, fullPage: true });
  };

  async function signUp(target: typeof page, locale: "pt-BR" | "en") {
    const english = locale === "en";
    await target.goto(`/${locale}/register`);
    await target.getByLabel(english ? "Name" : "Nome", { exact: true }).fill("Avaliação EiRadar");
    await target.getByLabel(english ? "Email" : "E-mail", { exact: true }).fill(`evaluation+${randomUUID()}@example.com`);
    await target.getByLabel(english ? "Password" : "Senha", { exact: true }).fill("Evaluation fixture only");
    await target.getByRole("button", { name: english ? "Create account" : "Criar conta" }).click();
    await expect(target).toHaveURL(new RegExp(`/${locale}/workspace$`));
  }

  await signUp(page, "pt-BR");
  const navigation = page.getByRole("navigation");
  await navigation.getByRole("link", { name: "Fontes" }).click();
  await expect(page.getByRole("heading", { name: "PNCP" })).toBeVisible();
  await expect(page.getByText("Nenhuma coleta realizada")).toHaveCount(3);
  await snapshot("sources");

  await navigation.getByRole("link", { name: "Evidências" }).click();
  await expect(page.getByRole("heading", { name: "Nenhuma evidência encontrada" })).toBeVisible();
  await page.goto("/pt-BR/workspace/evidence?start=invalid");
  await expect(page.getByRole("main").getByRole("alert")).toHaveText("Não foi possível concluir a operação.");
  await navigation.getByRole("link", { name: "Importações" }).click();
  await page.getByText("Cadastro manual", { exact: true }).click();
  const manual = page.locator("details").filter({ hasText: "Cadastro manual" });
  await manual.getByLabel("Identificador original").fill("synthetic-review-01");
  await manual.getByLabel("Nome da fonte").fill(origin);
  await manual.getByLabel("Título").fill(title);
  await manual.getByLabel("Descrição").fill("Registro criado para verificar o fluxo de evidências.");
  await manual.getByLabel("Referência original").fill("https://example.com/evaluation");
  await manual.getByLabel("Publicação", { exact: true }).fill("2026-04-20");
  await manual.getByLabel("País", { exact: true }).fill("BR");
  await manual.getByLabel("Valor", { exact: true }).fill("12500.45");
  await manual.getByLabel("Moeda", { exact: true }).fill("BRL");
  await manual.getByLabel("Fundamento da autorização").fill(basis);
  await manual.getByRole("checkbox").check();
  await manual.getByRole("button", { name: "Salvar evidência" }).click();
  await expect(manual.getByRole("status")).toHaveText("Evidência cadastrada");
  await page.getByText("Cadastro manual", { exact: true }).click();

  await page.getByText("Importar CSV", { exact: true }).click();
  const csv = page.locator("details").filter({ hasText: "Importar CSV" });
  const csvContent = `original_id,origin_label,title,country\nsynthetic-review-02,${origin},${csvTitle},BR\n`;
  await csv.getByLabel("Selecionar CSV UTF-8").setInputFiles({
    name: "avaliacao-sintetica.csv", mimeType: "text/csv", buffer: Buffer.from(csvContent),
  });
  await expect(csv.getByLabel("Conteúdo CSV")).toHaveValue(csvContent);
  await csv.getByLabel("Fundamento da autorização").fill(basis);
  await csv.getByRole("checkbox").check();
  await csv.getByRole("button", { name: "Validar CSV" }).click();
  await expect(csv.getByText("Aceitas 1 · Rejeitadas 0")).toBeVisible();
  await snapshot("import-preview");
  await csv.getByRole("button", { name: "Confirmar importação" }).click();
  await expect(csv.getByRole("status")).toHaveText("Importação enfileirada");
  await expect(async () => {
    await page.getByRole("button", { name: "Atualizar histórico" }).click();
    await expect(page.getByText("Processamento completo", { exact: true })).toBeVisible({ timeout: 1000 });
  }).toPass({ timeout: 20_000 });
  await page.getByText("Importar CSV", { exact: true }).click();
  await snapshot("import-history");

  await navigation.getByRole("link", { name: "Visão geral" }).click();
  await expect(page.getByRole("link", { name: csvTitle })).toBeVisible();
  await snapshot("workspace");
  await navigation.getByRole("link", { name: "Evidências" }).click();
  await expect(page.getByRole("heading", { name: "Evidências", exact: true })).toBeVisible();
  await expect(page.getByRole("link", { name: csvTitle })).toBeVisible();
  await snapshot("list");
  await page.getByLabel("Pesquisar texto").fill("estoque");
  await page.getByLabel("País", { exact: true }).fill("BR");
  await page.getByRole("button", { name: "Aplicar filtros" }).click();
  await expect(page.getByRole("link", { name: title })).toBeVisible();
  await expect(page.getByRole("link", { name: csvTitle })).toHaveCount(0);
  await page.getByRole("link", { name: title }).click();
  await expect(page.getByRole("link", { name: /Referência original/ })).toHaveAttribute("href", "https://example.com/evaluation");
  await expect(page.getByRole("heading", { name: "Histórico de revisões" })).toBeVisible();
  await expect(page.getByText(/R\$\s*12\.500,45/)).toBeVisible();
  const privatePath = new URL(page.url()).pathname;
  await snapshot("detail");

  const other = await browser.newPage({ baseURL: new URL(page.url()).origin });
  await signUp(other, "en");
  await other.goto("/en/workspace/evidence");
  await expect(other.getByRole("heading", { name: "No evidence found" })).toBeVisible();
  await other.goto(privatePath.replace("/pt-BR/", "/en/"));
  await expect(other.getByRole("heading", { name: "Page not found" })).toBeVisible();
  await other.close();

  await navigation.getByRole("link", { name: "Configurações" }).click();
  const preferences = page.getByRole("region", { name: "Preferências" });
  await preferences.getByLabel("Escuro").check();
  await preferences.getByRole("button", { name: "Salvar alterações" }).click();
  await expect(preferences.getByRole("status")).toHaveText("Alterações salvas.");
  await page.goto(privatePath);
  await expect(page.locator("html")).toHaveCSS("color-scheme", "dark");
  await snapshot("detail-dark");
  for (const route of ["/pt-BR/workspace/evidence", "/pt-BR/workspace/sources", "/pt-BR/workspace/imports", privatePath]) {
    await page.goto(route);
    for (const [width, height] of [[1440, 900], [1280, 800], [768, 1024], [390, 844], [360, 800]]) {
      await page.setViewportSize({ width, height });
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
    }
    const accessibility = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa"]).analyze();
    expect(accessibility.violations.map(({ id, nodes }) => ({ id, nodes: nodes.map((node) => node.target) }))).toEqual([]);
  }
  await page.goto("/pt-BR/workspace/evidence");
  await page.setViewportSize({ width: 390, height: 844 });
  await snapshot("mobile");
});
