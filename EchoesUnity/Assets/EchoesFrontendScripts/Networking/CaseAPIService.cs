using System;
using System.Collections.Generic;
using System.Net;
using System.Net.Http;
using System.Text;
using System.Threading.Tasks;
using UnityEngine;

public class CaseAPIService : MonoBehaviour
{
    public static CaseAPIService Instance;

    [SerializeField] private string baseURL = "http://127.0.0.1:8000/api/";
    private HttpClient client;
    private CookieContainer container;

    public bool hasSession => !string.IsNullOrWhiteSpace(GetCookieValue("sessionid"));
    public bool hasCSRFToken => !string.IsNullOrWhiteSpace(GetCookieValue("csrftoken"));

    // Keep a successful generation across retrieval failures, in the session that owns it.
    internal string PendingCaseId { get; private set; }
    internal CaseData LiveCase { get; private set; }
    internal bool LiveRequested { get; private set; }

    private void Awake()
    {
        if (Instance != null && Instance != this)
        {
            Destroy(this);
            return;
        }

        Instance = this;
        DontDestroyOnLoad(gameObject);
        InitializeClient();
    }

    public void InitializeClient()
    {
        if (client != null || Instance != this) return;

        container = new CookieContainer();
        var handler = new HttpClientHandler
        {
            CookieContainer = container,
            UseCookies = true,
            AllowAutoRedirect = false
        };
        client = new HttpClient(handler)
        {
            BaseAddress = new Uri(baseURL.TrimEnd('/') + "/"),
            Timeout = TimeSpan.FromSeconds(480)
        };
    }

    private void OnDestroy()
    {
        if (Instance != this) return;
        Instance = null;
        client?.Dispose();
        client = null;
        container = null;
    }

    public async Task<bool> CheckHealthAsyc()
    {
        try
        {
            using (var response = await client.GetAsync("health/"))
                return response.IsSuccessStatusCode;
        }
        catch (HttpRequestException) { return false; }
        catch (TaskCanceledException) { return false; }
    }

    private string GetCookieValue(string name)
    {
        if (container == null || client == null) return null;
        return container.GetCookies(client.BaseAddress)[name]?.Value;
    }

    private static Guid CaseId(string value)
    {
        if (!Guid.TryParseExact(value, "D", out var id) || id == Guid.Empty)
            throw new ArgumentException("Invalid case UUID.");
        return id;
    }

    private static async Task<T> ReadAsync<T>(HttpResponseMessage response) where T : class
    {
        if (!response.IsSuccessStatusCode)
            throw new HttpRequestException($"Case API returned HTTP {(int)response.StatusCode}.");

        string json = await response.Content.ReadAsStringAsync();
        return JsonUtility.FromJson<T>(json) ?? throw new InvalidOperationException("Empty response.");
    }

    private async Task<T> PostAsync<T>(string endpoint, string body, bool requireCsrf = true) where T : class
    {
        using (var request = new HttpRequestMessage(HttpMethod.Post, endpoint))
        {
            request.Content = new StringContent(body, Encoding.UTF8, "application/json");
            if (requireCsrf)
            {
                string token = GetCookieValue("csrftoken");
                if (!hasSession || string.IsNullOrWhiteSpace(token))
                    throw new InvalidOperationException("Missing play session or CSRF token.");
                request.Headers.Add("X-CSRFToken", token);
            }
            using (var response = await client.SendAsync(request))
                return await ReadAsync<T>(response);
        }
    }

    public async Task<CaseData> GenerateCaseAsync()
    {
        LiveRequested = true;
        var data = await PostAsync<CaseData>("cases/generate/", "{}", false);
        PendingCaseId = CaseId(data.id).ToString();
        ValidateCase(data);
        return data;
    }

    public async Task<CaseData> GetCaseAsync(string caseId)
    {
        Guid id = CaseId(caseId);
        using (var response = await client.GetAsync($"cases/{id}/"))
        {
            var data = await ReadAsync<CaseData>(response);
            if (CaseId(data.id) != id) throw new InvalidOperationException("Case ID mismatch.");
            ValidateCase(data);
            return data;
        }
    }

    private static void ValidateCase(CaseData data)
    {
        if (string.IsNullOrWhiteSpace(data.title) || string.IsNullOrWhiteSpace(data.introduction) ||
            string.IsNullOrWhiteSpace(data.crime_scene_description) || string.IsNullOrWhiteSpace(data.victim?.name) ||
            data.suspects == null || data.suspects.Length < 3 || data.suspects.Length > 5 ||
            data.clues == null || data.clues.Length == 0)
            throw new InvalidOperationException("Incomplete public case.");

        for (int i = 0; i < data.suspects.Length; i++)
        {
            var suspect = data.suspects[i];
            if (suspect?.id != $"suspect_{i + 1}" || string.IsNullOrWhiteSpace(suspect.name) ||
                string.IsNullOrWhiteSpace(suspect.alibi) || string.IsNullOrWhiteSpace(suspect.profile))
                throw new InvalidOperationException("Invalid suspect roster.");
        }
        foreach (var clue in data.clues)
            if (string.IsNullOrWhiteSpace(clue?.id) || string.IsNullOrWhiteSpace(clue.name))
                throw new InvalidOperationException("Invalid clue.");
    }

    public async Task<InvestigationData> GenerateInvestigationAsync(string caseID)
    {
        Guid id = CaseId(caseID);
        using (var response = await client.GetAsync($"cases/{id}/investigation/"))
        {
            var state = await ReadAsync<InvestigationData>(response);
            if (state.journal == null || state.available == null || state.additional_details == null)
                throw new InvalidOperationException("Incomplete investigation.");
            return state;
        }
    }

    internal async Task<InvestigationData> GetPlayableStateAsync(CaseData data)
    {
        var state = await GenerateInvestigationAsync(data.id);
        if (!hasSession || !hasCSRFToken || !string.IsNullOrWhiteSpace(state.solution?.culprit_id))
            throw new InvalidOperationException("Investigation is not playable.");

        var rounds = new Dictionary<string, int>();
        var ids = new HashSet<string>();
        foreach (var suspect in data.suspects)
            rounds.Add(suspect.id, 0);

        foreach (var entry in state.journal)
        {
            if (string.IsNullOrWhiteSpace(entry?.suspect_id) || !rounds.TryGetValue(entry.suspect_id, out int done) ||
                entry.round != done + 1 || entry.round > 3 || string.IsNullOrWhiteSpace(entry.id) ||
                !ids.Add(entry.id) || string.IsNullOrWhiteSpace(entry.question) || string.IsNullOrWhiteSpace(entry.answer))
                throw new InvalidOperationException("Invalid journal entry.");
            rounds[entry.suspect_id] = entry.round;
        }

        foreach (var suspect in data.suspects)
        {
            if (string.IsNullOrWhiteSpace(state.additional_details.GetDetails(suspect.id)))
                throw new InvalidOperationException("Missing suspect details.");
            int done = rounds[suspect.id];
            var next = state.available.GetRound(suspect.id);
            if (done == 3)
            {
                // JsonUtility can materialize an absent nested object with default fields.
                if (next != null && next.round != 0) throw new InvalidOperationException("Unexpected round.");
                continue;
            }
            if (next == null || next.round != done + 1 || next.questions?.Length != 3)
                throw new InvalidOperationException("Invalid round.");
            foreach (var option in next.questions)
                if (string.IsNullOrWhiteSpace(option?.id) || string.IsNullOrWhiteSpace(option.question) || !ids.Add(option.id))
                    throw new InvalidOperationException("Invalid question.");
        }
        return state;
    }

    internal void MarkLive(CaseData data)
    {
        LiveCase = data;
        PendingCaseId = null;
    }

    [Serializable] private class QuestionSelection { public string question_id; }
    [Serializable] private class Accusation { public string suspect_id; }

    public async Task<JournalEntryData> InterrogateAsync(string caseId, string questionId)
    {
        if (string.IsNullOrWhiteSpace(questionId)) throw new ArgumentException("Missing question ID.");
        string json = JsonUtility.ToJson(new QuestionSelection { question_id = questionId });
        var entry = await PostAsync<JournalEntryData>($"cases/{CaseId(caseId)}/interrogate/", json);
        if (entry.id != questionId || string.IsNullOrWhiteSpace(entry.suspect_id) ||
            entry.round < 1 || entry.round > 3 || string.IsNullOrWhiteSpace(entry.answer) ||
            string.IsNullOrWhiteSpace(entry.question))
            throw new InvalidOperationException("Invalid interrogation response.");
        return entry;
    }

    public async Task<SolutionData> AccuseAsync(string caseId, string suspectId)
    {
        if (string.IsNullOrWhiteSpace(suspectId)) throw new ArgumentException("Missing suspect ID.");
        string json = JsonUtility.ToJson(new Accusation { suspect_id = suspectId });
        var result = await PostAsync<SolutionData>($"cases/{CaseId(caseId)}/accuse/", json);
        if (result.accused_id != suspectId || string.IsNullOrWhiteSpace(result.culprit_id) ||
            result.evidence_ids == null || string.IsNullOrWhiteSpace(result.explanation) ||
            string.IsNullOrWhiteSpace(result.actual_sequence) || result.correct != (result.culprit_id == suspectId))
            throw new InvalidOperationException("Invalid accusation response.");
        return result;
    }
}
