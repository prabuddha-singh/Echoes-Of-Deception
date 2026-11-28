using Unity.VisualScripting;
using UnityEngine;

public class CaseManager : MonoBehaviour
{
    public static CaseManager Instance { get; private set; }

    public CaseData CurrentCase { get; private set; }

    void Awake()
    {
        if (Instance != null && Instance != this)
        {
            Destroy(gameObject);
            return;
        }
        Instance = this;
        DontDestroyOnLoad(gameObject);
    }

    public void setCase(CaseData caseData)
    {
        if (caseData == null)
        {
            Debug.Log("No case data found");
            return;
        }
        CurrentCase = caseData;
        Debug.Log("Case Stored: " + CurrentCase.title);
    }
}
