using UnityEngine;
using System;
using System.Net;
using System.Net.Http;
using System.Threading.Tasks;
using UnityEngine.PlayerLoop;
using UnityEditor.Tilemaps;
using UnityEditor.PackageManager;
using System.Text;
using UnityEditor.PackageManager.Requests;
using System.Runtime.CompilerServices;

public class CaseAPIService : MonoBehaviour
{
    public static CaseAPIService Instance;

    [SerializeField] private string baseURL = "http://127.0.0.1:8000/api/";
    private HttpClient client;
    private CookieContainer container;

    public bool hasSession => !string.IsNullOrWhiteSpace("sessionid");
    public bool hasCSRFToken => !string.IsNullOrWhiteSpace("csrftoken");
    void Awake()
    {
        if (Instance != this && Instance != null)
        {
            Destroy(Instance);
            return;
        }

        Instance = this;
        DontDestroyOnLoad(gameObject);

        InitializeClient();
    }

    public void InitializeClient()
    {
        container = new CookieContainer();

        HttpClientHandler handler = new HttpClientHandler
        {
            CookieContainer = container,
            UseCookies = true,
            AllowAutoRedirect = false
        };

        client = new HttpClient(handler);
        client.BaseAddress = new Uri(baseURL);
        client.Timeout = TimeSpan.FromSeconds(480);
    }

    public async Task<bool> CheckHealthAsyc()
    {
        try
        {
            using (HttpResponseMessage response = await client.GetAsync("health/"))
            {
                return response.IsSuccessStatusCode;
            }
        }
        catch (HttpRequestException)
        {
            Debug.Log("Could not connect to backend");
            return false;
        }
        catch (TaskCanceledException)
        {
            Debug.Log("Request timed out");
            return false;
        }
    }

    public async Task<CaseData> GetCaseAsync(string caseId)
    {
        if (!Guid.TryParse(caseId, out Guid validID))
        {
            Debug.Log("invalid case id");
        }

        using (HttpResponseMessage response = await client.GetAsync($"cases/{validID}/"))
        {
            if (!response.IsSuccessStatusCode)
            {
                throw new HttpRequestException($"Case Retrieval failed HTTP:{(int)response.StatusCode}");
            }

            string json = await response.Content.ReadAsStringAsync();

            CaseData caseData = JsonUtility.FromJson<CaseData>(json);

            if (caseData == null || !Guid.TryParse(caseData.id, out Guid receivedID) || validID != receivedID)
            {
                throw new InvalidOperationException("Invalid case response");
            }

            return caseData;
        }
    }

    private string GetCookieValue(string cookieName)
    {
        if (container == null || client == null) return null;

        CookieCollection cookies = container.GetCookies(client.BaseAddress);

        Cookie cookie = cookies[cookieName];

        return cookie?.Value;
    }

    private async Task<T> PostAsync<T>(string endpoint, string jsonBody, bool requireCsrf = true) where T : class
    {
        using (HttpRequestMessage request = new HttpRequestMessage(HttpMethod.Post, endpoint))
        {
            request.Content = new StringContent(jsonBody, Encoding.UTF8, "application/json");


            if (requireCsrf)
            {
                string csrfToken = GetCookieValue("csrfToken");

                if (string.IsNullOrWhiteSpace(csrfToken)) throw new InvalidOperationException("CSRF Token unavailable");

                request.Headers.Add("X-CsrfToken", csrfToken);
            }

            using(HttpResponseMessage response = await client.SendAsync(request))
            {
                if (!response.IsSuccessStatusCode)
                {
                    throw new HttpRequestException($"POST Request failed HTTP:{(int)response.StatusCode}");
                }

                string json = await response.Content.ReadAsStringAsync();

                T result = JsonUtility.FromJson<T>(json);

                return result;
            }

        }
    }

    public async Task<CaseData> GenerateCaseAsync()
    {
        CaseData generatedCase = await PostAsync<CaseData>("cases/generate/","{}",false);

        if(!Guid.TryParse(generatedCase.id, out _)||
            generatedCase.suspects == null ||
            generatedCase.clues == null)
        {
            throw new InvalidOperationException("Generated case contains invalid data");
        }

        return generatedCase;
    }

    public async Task<InvestigationData> GenerateInvestigationAsync(string caseID)
    {
        if(!Guid.TryParse(caseID , out Guid validID))
        {
            throw new ArgumentException("Invalid case id");
        }

        using(HttpResponseMessage response = await client.GetAsync($"cases/{validID}/investigation/"))
        {
            if (!response.IsSuccessStatusCode)
            {
                throw new HttpRequestException($"Investigation retrieval failed HTTP:{(int)response.StatusCode}");
            }

            string json = await response.Content.ReadAsStringAsync();

            InvestigationData investigation = JsonUtility.FromJson<InvestigationData>(json);

            if(investigation == null || investigation.journal == null || investigation.available == null)
            {
                throw new InvalidOperationException("Invalid investigation response");
            }

            return investigation;
        }
    }
    public void Oestroy()
    {
        if (Instance == this)
        {
            client?.Dispose();
            Instance = null;
        }
    }
}
