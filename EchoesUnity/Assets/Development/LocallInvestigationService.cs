#if UNITY_EDITOR
using UnityEngine;
using UnityEditor;
using System.Collections.Generic;
using NUnit.Framework;

public class LocalInvestigationService : MonoBehaviour
{
    public static LocalInvestigationService Instance {get; private set;}
    private const string InvestigationPath = "Assets/DevFixtures/MidnightHarborInvestigation.json";

    private LocalInvestigationData investigationData;
    private readonly List<JournalEntryData> journal = new();

    public bool IsInitilaized => investigationData != null;

    void Awake()
    {
        if(Instance != null && Instance != this)
        {
            Destroy(gameObject);
            return;
        }
        Instance = this;
        DontDestroyOnLoad(gameObject);
    }

    public bool Initialize(CaseData caseData)
    {
        investigationData = null;
        journal.Clear();

        if(caseData == null || caseData.suspects == null)
        {
            Debug.Log("Invalid case data");
            return false;
        }
        TextAsset jsonFile = AssetDatabase.LoadAssetAtPath<TextAsset>(InvestigationPath);

        if(jsonFile == null)
        {
            Debug.Log("Empty investigation data");
            return false;
        }

        LocalInvestigationData data = null;
        try
        {
            data = JsonUtility.FromJson<LocalInvestigationData>(jsonFile.text);
        }
        catch(System.Exception exception)
        {
            Debug.Log(exception.Message);
        } 

        if(data == null || data.question_bank == null)
        {
            Debug.Log("Invalid investigation data");
            return false;
        }
        if(data.case_id != caseData.id)
        {
            Debug.Log("invalid case id");
            return false;
        }
        int expectedQuestions = caseData.suspects.Length *3 *3;

        if(data.question_bank.Length != expectedQuestions)
        {
            Debug.Log("invalid question size");
            return false;
        }

        if(data.solution == null || string.IsNullOrWhiteSpace(data.solution.culprit_id))
        {
            Debug.Log("Incomplete investigation data : no culptit id OR no final solution");
            return false;
        }
        investigationData = data;
        Debug.Log("===== LOCAL INVESTIGATION =====");
        Debug.Log("Case ID: " + investigationData.case_id);
        Debug.Log("Total Questions: " + investigationData.question_bank.Length);
        Debug.Log("Journal Entries: " + journal.Count);
        Debug.Log("Investigation initialized successfully.");

        return true;
    }

}
#endif