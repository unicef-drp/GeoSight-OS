import { expect, test } from "@playwright/test";

const csrfTokenFromContext = async (page: any): Promise<string> => {
  await page.waitForLoadState("domcontentloaded");
  return (await page.evaluate("csrfmiddlewaretoken")) || "";
};

test.describe("User and group v1 bulk delete API permissions", () => {
  for (const resource of ["users", "groups"]) {
    test(`Contributor cannot bulk delete ${resource}`, async ({ page }) => {
      await page.goto("/admin/project/");

      const csrfToken = await csrfTokenFromContext(page);
      expect(csrfToken.length).toBeGreaterThan(0);

      const listResponse = await page.request.get(`/api/v1/${resource}/`);
      expect(listResponse.status()).toBe(200);

      const response = await page.request.delete(`/api/v1/${resource}/`, {
        headers: {
          "X-CSRFToken": csrfToken,
          Referer: page.url(),
        },
        data: { ids: [0] },
      });
      expect(response.status()).toBe(403);
      expect(await response.text()).not.toContain("CSRF");
    });
  }
});
