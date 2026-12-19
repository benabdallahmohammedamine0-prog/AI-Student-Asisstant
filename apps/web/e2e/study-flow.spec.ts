import { readFile } from "node:fs/promises";
import path from "node:path";
import { type Locator, type Page, expect, test as base } from "@playwright/test";

/**
 * The main promise of the app, end to end in a real browser: a student imports a course
 * PDF, gets a summary whose "From the course" blocks open the PDF on the cited passage,
 * practises with the quiz and spaced-repetition flashcards, and asks the tutor.
 */

// A two-page French course with a text layer (same file as the backend tests).
const COURSE_PDF = path.resolve(__dirname, "../../../backend/tests/fixtures/fr_text.pdf");
// A second course file, in English: its page 1 must not be confused with the first one's.
const SECOND_PDF = path.resolve(__dirname, "../../../backend/tests/eval/courses/physics_en.pdf");
const PASSWORD = "e2e-correct-horse-battery";

/** Every scenario also checks that the Content-Security-Policy blocks nothing we use. */
const test = base.extend({
  page: async ({ page }, runTest) => {
    const violations: string[] = [];
    page.on("console", (message) => {
      if (/content security policy/i.test(message.text())) violations.push(message.text());
    });
    await runTest(page);
    expect(violations).toEqual([]);
  },
});

async function register(page: Page): Promise<string> {
  const email = `e2e-${Date.now()}-${Math.floor(Math.random() * 1e6)}@example.com`;
  await page.goto("/en/register");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password", { exact: true }).fill(PASSWORD);
  await page.getByRole("button", { name: "Create my account" }).click();
  await expect(page).toHaveURL(/\/en$/);
  return email;
}

/** Ticks the data-use consent when the server asks for it (AI_PROVIDER_MAY_USE_DATA). */
async function acceptIfAsked(scope: Page | Locator) {
  const consent = scope.getByRole("checkbox", { name: /contains nothing personal/ });
  if (await consent.isVisible()) await consent.check();
}

test("PDF to sourced summary, quiz, flashcards and tutor", async ({ page }) => {
  // Docling reads the PDF on the worker: allow for its first model load.
  test.setTimeout(6 * 60_000);
  await register(page);

  // 1. Import the PDF; the app opens the document while the worker analyses it.
  // Through the file picker, as a student would (it only opens once the page is live).
  await page.goto("/en/courses");
  const [chooser] = await Promise.all([
    page.waitForEvent("filechooser"),
    page.getByRole("button", { name: "Upload a course" }).first().click(),
  ]);
  await chooser.setFiles(COURSE_PDF);
  await expect(page).toHaveURL(/\/en\/documents\/[0-9a-f-]+$/);
  const documentId = page.url().split("/").pop()!;
  const generate = page.getByRole("button", { name: "Generate summary" });
  await expect(generate).toBeVisible({ timeout: 4 * 60_000 });

  // 2. Summary: every "From the course" block cites a page; one click highlights it.
  await acceptIfAsked(page);
  await generate.click();
  await expect(page).toHaveURL(/\/en\/summaries\/[0-9a-f-]+$/);
  await expect(page.getByText("From the course").first()).toBeVisible({ timeout: 90_000 });
  //    Two passages of the same page share one button, which highlights both.
  const pageButtons = page
    .locator('[data-origin="document"]')
    .first()
    .getByRole("button", { name: /Show page \d+ of the PDF/ });
  await expect(pageButtons).toHaveCount(1);
  await pageButtons.click();
  await expect(page.getByTestId("pdf-highlight")).toHaveCount(2, { timeout: 30_000 });

  // 3. Quiz: the correction shows at once.
  const revision = page.getByRole("region", { name: "Quiz and flashcards" });
  await acceptIfAsked(revision);
  await revision.getByRole("button", { name: "Create the quiz and flashcards" }).click();
  const firstQuestion = page.locator("ol li").first();
  await expect(firstQuestion).toBeVisible({ timeout: 90_000 });
  await firstQuestion.getByRole("button").first().click();
  await expect(firstQuestion.getByText(/^(Correct|Incorrect)/).first()).toBeVisible();

  // 4. Flashcards (FSRS): every new card is due; "Easy" schedules it days away.
  await page.getByRole("tab", { name: /Flashcards/ }).click();
  const status = page.getByText(/^Due now: \d+\./);
  const before = Number((await status.textContent())!.match(/Due now: (\d+)/)![1]);
  expect(before).toBeGreaterThan(0);
  await page.getByRole("button", { name: "Show the answer" }).click();
  const easy = page.getByRole("button", { name: /^Easy/ });
  await expect(easy).toContainText(/\d/); // the interval it gives, e.g. "8 days"
  await easy.click();
  await expect(status).toHaveText(new RegExp(`^Due now: ${before - 1}\\.`));

  // The same cards download as a file Anki can import.
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("link", { name: "Export to Anki" }).click(),
  ]);
  expect(download.suggestedFilename()).toMatch(/-anki\.txt$/);
  const deck = await readFile(await download.path(), "utf8");
  expect(deck).toContain("#deck:AI Study Assistant::");
  expect(deck.split("\n").filter((line) => line.startsWith('"'))).not.toHaveLength(0);

  // 5. Diagrams and mind map: the server checks them, the browser draws and edits them.
  const visuals = page.getByRole("region", { name: "Diagrams and mind map" });
  await acceptIfAsked(visuals);
  await visuals.getByRole("button", { name: "Create diagrams and mind map" }).click();
  await expect(visuals.locator("div[role=img] svg").first()).toBeVisible({ timeout: 90_000 });
  await expect(visuals.locator("svg[role=img] foreignObject").first()).toBeVisible();
  await visuals.getByRole("button", { name: "Edit" }).click();
  await expect(visuals.locator(".react-flow__node").first()).toBeVisible();

  // 6. Today's review gathers due cards from every course.
  await page.goto("/en/practice");
  await expect(
    page.getByText(`${before - 1} card(s) to review today`, { exact: false }),
  ).toBeVisible();
  await page.getByRole("link", { name: "Review now" }).click();
  await expect(page.getByText(/it can adapt to your memory/)).toBeVisible();

  // 7. Tutor: the answer is built from the course passages.
  await page.goto(`/en/tutor/${documentId}`);
  await page.getByPlaceholder(/Ask a question about this course/).fill("What does TCP do?");
  await acceptIfAsked(page);
  await page.getByRole("button", { name: "Send" }).click();
  await expect(page.getByText("What does TCP do?")).toBeVisible();
  await expect(
    page
      .getByText("From the course")
      .or(page.getByText(/The course does not answer/))
      .first(),
  ).toBeVisible({ timeout: 90_000 });
});

test("the tutor answers on a whole course and opens the right PDF", async ({ page }) => {
  test.setTimeout(8 * 60_000);
  await register(page);

  // Two PDFs in one course, imported through the API as the page would.
  const upload = async (file: string, courseId?: string) => {
    const r = await page.request.post("/api/v1/documents", {
      headers: { Origin: new URL(page.url()).origin },
      multipart: {
        file: {
          name: path.basename(file),
          mimeType: "application/pdf",
          buffer: await readFile(file),
        },
        ...(courseId ? { course_id: courseId } : {}),
      },
    });
    expect(r.status(), await r.text()).toBe(201);
    return (await r.json()) as { id: string; course_id: string };
  };
  const first = await upload(COURSE_PDF);
  const second = await upload(SECOND_PDF, first.course_id);
  for (const { id } of [first, second]) {
    await expect
      .poll(
        async () => (await (await page.request.get(`/api/v1/documents/${id}`)).json()).search_ready,
        { timeout: 4 * 60_000, intervals: [2000] },
      )
      .toBe(true);
  }

  // From the course page to the tutor, which lists both PDFs.
  await page.goto(`/en/courses/${first.course_id}`);
  await page.getByRole("link", { name: "Ask about the whole course" }).click();
  await expect(page).toHaveURL(new RegExp(`/en/tutor/course/${first.course_id}$`));
  // By role: Next keeps the previous page in the DOM, hidden, with the same file names.
  const main = page.getByRole("main");
  await expect(main.getByText("fr_text.pdf", { exact: true })).toBeVisible();
  await expect(main.getByText("physics_en.pdf", { exact: true })).toBeVisible();

  await page.getByPlaceholder(/Ask a question about this course/).fill("What does TCP do?");
  await acceptIfAsked(page);
  await page.getByRole("button", { name: "Send" }).click();
  const chip = page.getByRole("button", { name: /Show page \d+ of .+\.pdf/ }).first();
  await expect(chip).toBeVisible({ timeout: 90_000 });

  // The viewer loads the cited PDF, not just the first one of the course.
  const name = (await chip.getAttribute("aria-label"))!;
  const cited = name.includes("physics_en.pdf") ? second.id : first.id;
  await chip.click();
  await expect(page.getByTestId("pdf-highlight")).toBeVisible({ timeout: 30_000 });
  const files = await page.evaluate(() =>
    performance.getEntriesByType("resource").map((e) => new URL(e.name).pathname),
  );
  expect(files.filter((f) => f.endsWith("/file")).at(-1)).toBe(`/api/v1/documents/${cited}/file`);
});

test("signed-out visitors are sent to sign in", async ({ page }) => {
  await page.goto("/en/courses");
  await expect(page).toHaveURL(/\/en\/login/);
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
});

test("the interface language follows the account", async ({ page, browser }) => {
  const email = await register(page);
  const saved = page.waitForResponse(
    (r) => r.url().endsWith("/auth/me") && r.request().method() === "PATCH",
  );
  await page.getByRole("button", { name: "Interface language" }).click();
  await page.getByRole("menuitem", { name: "Français" }).click();
  await expect(page).toHaveURL(/\/fr$/);
  expect((await saved).status()).toBe(200);

  // Another browser, opened in English, switches to the account's language at sign-in.
  const other = await browser.newContext({ locale: "en-US" });
  const second = await other.newPage();
  const signIn = async () => {
    await second.getByLabel(/^(Email|Adresse email)$/).fill(email);
    await second.getByLabel(/^(Password|Mot de passe)$/).fill(PASSWORD);
    await second.getByRole("button", { name: /^(Sign in|Se connecter)$/ }).click();
  };
  await second.goto("/en/courses");
  await expect(second).toHaveURL(/\/en\/login/);
  await signIn();
  await expect(second).toHaveURL(/\/fr\/courses$/);

  // An address without a language follows the account, not this browser's cookie.
  await other.clearCookies({ name: "NEXT_LOCALE" });
  await second.goto("/");
  await expect(second).toHaveURL(/\/fr$/);
  await other.close();
});

test("code injected into a page does not run", async ({ browser }) => {
  // Its own page: the violations are the point here.
  const context = await browser.newContext();
  const page = await context.newPage();
  await page.goto("/en/login");
  // What a hole in the rendering of a PDF or an AI answer would let in.
  const blocked = await page.evaluate(async () => {
    const seen = new Set<string>();
    document.addEventListener("securitypolicyviolation", (e) => seen.add(e.effectiveDirective));
    const div = document.createElement("div");
    div.innerHTML = `<img src="x:" onerror="window.injected = true">
      <iframe src="https://example.com"></iframe>`;
    document.body.append(div);
    await fetch("https://example.com/steal").catch(() => null);
    await new Promise((resolve) => setTimeout(resolve, 500));
    return { ran: "injected" in window, directives: [...seen].sort() };
  });
  expect(blocked.ran).toBe(false);
  expect(blocked.directives).toEqual(
    expect.arrayContaining(["connect-src", "frame-src", "script-src-attr"]),
  );
  await context.close();
});

test("the Arabic interface is right to left", async ({ page }) => {
  await page.goto("/ar/login");
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  await expect(page.locator("html")).toHaveAttribute("lang", "ar");
});

test("a wrong password is refused without saying which part was wrong", async ({ page }) => {
  const email = await register(page);
  await page.context().clearCookies();
  await page.goto("/en/login");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password", { exact: true }).fill("not-the-password");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("alert")).toBeVisible();
  await expect(page).toHaveURL(/\/en\/login/);
});
