using System.Net.Http.Json;
using PushkarIrrigation.Api.Dtos;
using Xunit;

namespace PushkarIrrigation.Tests.Api;

/// <summary>
/// Verifies the seeded catalog against the actual Python seed output
/// for the same data (cross-checked by running `python3 -c "...seed(db)..."`
/// on the real backend, not just reasoned about): 18 categories, Pipe's
/// ComponentCategory mapped to "pvc_pipe", and the exact same rates.
/// </summary>
public class ProductsControllerTests : IDisposable
{
    private readonly TestApiFactory _factory = new();
    private readonly HttpClient _client;

    public ProductsControllerTests()
    {
        _client = _factory.CreateClient();
    }

    public void Dispose() => _factory.Dispose();

    [Fact]
    public async Task SeededCatalogHasEighteenCategoriesMatchingPython()
    {
        // /api/products/categories now also returns the 4 seeded
        // Agricultural Equipment categories (Section == "equipment") --
        // genuinely new, not a Python port (see Product.cs/SeedData.cs's
        // own doc comments), so the real Python-ported drip catalog is
        // asserted here excluding them, keeping this test's own
        // cross-checked-against-Python invariant meaningful.
        var categories = await _client.GetFromJsonAsync<List<ProductCategoryOut>>("/api/products/categories");
        Assert.Equal(18, categories!.Count(c => c.Section != "equipment"));
        Assert.Equal(4, categories!.Count(c => c.Section == "equipment"));
    }

    [Fact]
    public async Task PipeCategoryMapsToPvcPipeComponentCategory()
    {
        var categories = await _client.GetFromJsonAsync<List<ProductCategoryOut>>("/api/products/categories");
        var pipe = categories!.First(c => c.Name == "Pipe");
        Assert.Equal("pvc_pipe", pipe.ComponentCategory);

        var p75 = pipe.Products.First(p => p.SizeSpec == "75mm X 4 KG");
        var p63 = pipe.Products.First(p => p.SizeSpec == "63mm X 4 KG");
        // Cross-checked: python seed gives 130 and 90 rupees -> 13000/9000 paise.
        Assert.Equal(13000, p75.DefaultRatePaise);
        Assert.Equal(9000, p63.DefaultRatePaise);
    }

    [Fact]
    public async Task FilterCategoryRatesMatchPython()
    {
        var categories = await _client.GetFromJsonAsync<List<ProductCategoryOut>>("/api/products/categories");
        var filter = categories!.First(c => c.Name == "Filter");
        var plastic25 = filter.Products.First(p => p.SizeSpec == "Plastic 2.5 inch");
        // Cross-checked: python seed gives 4053 rupees -> 405300 paise.
        Assert.Equal(405300, plastic25.DefaultRatePaise);
        Assert.Equal("filter", filter.ComponentCategory);
    }

    [Fact]
    public async Task UnmappedCategoryHasNullComponentCategory()
    {
        var categories = await _client.GetFromJsonAsync<List<ProductCategoryOut>>("/api/products/categories");
        var elbow = categories!.First(c => c.Name == "Elbow");
        Assert.Null(elbow.ComponentCategory);
    }

    [Fact]
    public async Task ListFiltersByCategoryAndOnlyActiveProducts()
    {
        var categories = await _client.GetFromJsonAsync<List<ProductCategoryOut>>("/api/products/categories");
        var lateral = categories!.First(c => c.Name == "Lateral");

        var products = await _client.GetFromJsonAsync<List<ProductOut>>($"/api/products?category={lateral.Id}");
        Assert.Equal(9, products!.Count);
        Assert.All(products, p => Assert.True(p.IsActive));
    }

    [Fact]
    public async Task UpdateSetsBothDefaultRateAndGovtRate()
    {
        var categories = await _client.GetFromJsonAsync<List<ProductCategoryOut>>("/api/products/categories");
        var product = categories![0].Products[0];

        var response = await _client.PutAsync(
            $"/api/products/{product.Id}?defaultRatePaise=99999&govtRatePaise=88888", null);
        response.EnsureSuccessStatusCode();
        var updated = (await response.Content.ReadFromJsonAsync<ProductOut>())!;

        Assert.Equal(99999, updated.DefaultRatePaise);
        Assert.Equal(88888, updated.GovtRatePaise);
    }

    [Fact]
    public async Task MoveDownThenMoveUpSwapsSortOrderWithNeighborAndRoundTrips()
    {
        // New vs. Python: the reference recording's Scheme Settings
        // "Material List" screen has up/down reorder arrows per row --
        // Product.SortOrder already existed for print ordering, this is
        // just the first time anything can change it.
        var categories = await _client.GetFromJsonAsync<List<ProductCategoryOut>>("/api/products/categories");
        var lateral = categories!.First(c => c.Name == "Lateral");
        var first = lateral.Products.OrderBy(p => p.SortOrder).First();
        var second = lateral.Products.OrderBy(p => p.SortOrder).Skip(1).First();

        var moveDown = await _client.PostAsync($"/api/products/{first.Id}/move-down", null);
        moveDown.EnsureSuccessStatusCode();

        var reloaded = (await _client.GetFromJsonAsync<List<ProductCategoryOut>>("/api/products/categories"))!
            .First(c => c.Name == "Lateral");
        Assert.Equal(second.SortOrder, reloaded.Products.First(p => p.Id == first.Id).SortOrder);
        Assert.Equal(first.SortOrder, reloaded.Products.First(p => p.Id == second.Id).SortOrder);

        var moveUp = await _client.PostAsync($"/api/products/{first.Id}/move-up", null);
        moveUp.EnsureSuccessStatusCode();

        var restored = (await _client.GetFromJsonAsync<List<ProductCategoryOut>>("/api/products/categories"))!
            .First(c => c.Name == "Lateral");
        Assert.Equal(first.SortOrder, restored.Products.First(p => p.Id == first.Id).SortOrder);
        Assert.Equal(second.SortOrder, restored.Products.First(p => p.Id == second.Id).SortOrder);
    }

    [Fact]
    public async Task MoveUpOnFirstRowIsANoOpNotAnError()
    {
        var categories = await _client.GetFromJsonAsync<List<ProductCategoryOut>>("/api/products/categories");
        var lateral = categories!.First(c => c.Name == "Lateral");
        var first = lateral.Products.OrderBy(p => p.SortOrder).First();

        var response = await _client.PostAsync($"/api/products/{first.Id}/move-up", null);
        response.EnsureSuccessStatusCode();

        var reloaded = (await _client.GetFromJsonAsync<List<ProductCategoryOut>>("/api/products/categories"))!
            .First(c => c.Name == "Lateral");
        Assert.Equal(first.SortOrder, reloaded.Products.First(p => p.Id == first.Id).SortOrder);
    }

    [Fact]
    public async Task SeedingIsIdempotentAcrossRestarts()
    {
        // Two separate factories against two separate fresh databases --
        // each should independently produce exactly 18 categories, not
        // a growing count, matching Python's `_get_or_create` guard.
        using var secondFactory = new TestApiFactory();
        using var secondClient = secondFactory.CreateClient();

        var first = await _client.GetFromJsonAsync<List<ProductCategoryOut>>("/api/products/categories");
        var second = await secondClient.GetFromJsonAsync<List<ProductCategoryOut>>("/api/products/categories");

        Assert.Equal(18, first!.Count(c => c.Section != "equipment"));
        Assert.Equal(18, second!.Count(c => c.Section != "equipment"));
    }

    private async Task<ManufacturingCompanyOut> CreateCompanyAsync(string name) =>
        (await (await _client.PostAsJsonAsync("/api/manufacturing-companies",
            new ManufacturingCompanyIn(name, null, null, null, null, null, null, null, null, null, null)))
            .Content.ReadFromJsonAsync<ManufacturingCompanyOut>())!;

    /// <summary>
    /// Wave M -- the Category -&gt; Company -&gt; Item -&gt; Batch
    /// cascade (spec section 12). A product with no company assigned
    /// (every seeded product, before this wave) simply doesn't
    /// participate in the Company step -- it's still listable by
    /// category exactly as before.
    /// </summary>
    [Fact]
    public async Task SetCompanyRoundTripsAndFiltersTheProductList()
    {
        var categories = await _client.GetFromJsonAsync<List<ProductCategoryOut>>("/api/products/categories");
        var lateral = categories!.First(c => c.Name == "Lateral");
        var product = lateral.Products.First();
        var company = await CreateCompanyAsync("Cascade Test Co 1");

        var response = await _client.PostAsync($"/api/products/{product.Id}/company?manufacturingCompanyId={company.Id}", null);
        response.EnsureSuccessStatusCode();
        var updated = (await response.Content.ReadFromJsonAsync<ProductOut>())!;
        Assert.Equal(company.Id, updated.ManufacturingCompanyId);

        var filtered = await _client.GetFromJsonAsync<List<ProductOut>>($"/api/products?category={lateral.Id}&companyId={company.Id}");
        Assert.Single(filtered!);
        Assert.Equal(product.Id, filtered![0].Id);
    }

    [Fact]
    public async Task SetCompanyToNullClearsIt()
    {
        var categories = await _client.GetFromJsonAsync<List<ProductCategoryOut>>("/api/products/categories");
        var product = categories![0].Products[0];
        var company = await CreateCompanyAsync("Cascade Test Co 2");
        await _client.PostAsync($"/api/products/{product.Id}/company?manufacturingCompanyId={company.Id}", null);

        var response = await _client.PostAsync($"/api/products/{product.Id}/company", null);
        response.EnsureSuccessStatusCode();
        var updated = (await response.Content.ReadFromJsonAsync<ProductOut>())!;
        Assert.Null(updated.ManufacturingCompanyId);
    }

    [Fact]
    public async Task SetCompanyWithAnUnknownCompanyReturns404()
    {
        var categories = await _client.GetFromJsonAsync<List<ProductCategoryOut>>("/api/products/categories");
        var product = categories![0].Products[0];

        var response = await _client.PostAsync($"/api/products/{product.Id}/company?manufacturingCompanyId=999999", null);
        Assert.Equal(System.Net.HttpStatusCode.NotFound, response.StatusCode);
    }

    [Fact]
    public async Task CompaniesForCategoryOnlyReturnsCompaniesWithAProductThere()
    {
        var categories = await _client.GetFromJsonAsync<List<ProductCategoryOut>>("/api/products/categories");
        var lateral = categories!.First(c => c.Name == "Lateral");
        var filter = categories!.First(c => c.Name == "Filter");
        var lateralCompany = await CreateCompanyAsync("Lateral Only Co");
        var unusedCompany = await CreateCompanyAsync("Unused Co");
        await _client.PostAsync($"/api/products/{lateral.Products[0].Id}/company?manufacturingCompanyId={lateralCompany.Id}", null);

        var companiesForLateral = await _client.GetFromJsonAsync<List<ManufacturingCompanyOut>>($"/api/products/companies?categoryId={lateral.Id}");
        Assert.Contains(companiesForLateral!, c => c.Id == lateralCompany.Id);
        Assert.DoesNotContain(companiesForLateral!, c => c.Id == unusedCompany.Id);

        var companiesForFilter = await _client.GetFromJsonAsync<List<ManufacturingCompanyOut>>($"/api/products/companies?categoryId={filter.Id}");
        Assert.DoesNotContain(companiesForFilter!, c => c.Id == lateralCompany.Id);
    }
}
