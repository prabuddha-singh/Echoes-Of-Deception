using System.Collections;
using UnityEngine;
using UnityEngine.UI;
using TMPro;

public class AccusationUIController : MonoBehaviour
{
    [Header("Image library")]
    [SerializeField] private CaseImageLibrary imageLibrary;

    [Header("Suspect Container")]
    [SerializeField] private Transform suspectContainer;
    [SerializeField] private SuspectCard suspectCardPrefab;

    [Header("Enlarged accusation canvas")]
    [SerializeField] private CanvasGroup enlargementCanvas;
    [SerializeField] private TMP_Text enlargedName;
    [SerializeField] private Image enlargedPortrait;

    [Header("Navigation")]
    [SerializeField] private Button ReturnButton;
    [SerializeField] private Button AccuseButton;

    [Header("SelectionPanel")]
    [SerializeField] private CanvasGroup selectionPanel;


    private SuspectData selectedSuspect;
    private bool isAccusing;

    private CaseManager caseManager;

    void Awake()
    {
        CloseEnlargedPanel();
        ReturnButton.onClick.AddListener(CloseEnlargedPanel);
        AccuseButton.onClick.AddListener(OnAccuseClicked);
    }

    private IEnumerator Start()
    {
        yield return null;

        caseManager = CaseManager.Instance;

        if (caseManager == null || !caseManager.hasCase) yield break;

        PopulateSuspects();
    }

    private void PopulateSuspects()
    {
        foreach (SuspectData suspect in caseManager.CurrentCase.suspects)
        {
            SuspectCard card = Instantiate(suspectCardPrefab, suspectContainer);

            Sprite portrait = imageLibrary.GetSuspectImage(suspect.image_id);

            card.Initialize(suspect, portrait, OnSuspectSelected);
        }
    }

    private void OnSuspectSelected(SuspectData suspect)
    {
        selectedSuspect = suspect;
        enlargedPortrait.sprite = imageLibrary.GetSuspectImage(suspect.image_id);
        enlargedName.text = suspect.name;

        enlargementCanvas.alpha = 1;
        enlargementCanvas.interactable = true;
        enlargementCanvas.blocksRaycasts = true;

        selectionPanel.blocksRaycasts = false;
        selectionPanel.interactable = false;
    }

    private void CloseEnlargedPanel()
    {
        enlargementCanvas.alpha = 0;
        enlargementCanvas.blocksRaycasts = false;
        enlargementCanvas.interactable = false;

        selectionPanel.interactable = true;
        selectionPanel.blocksRaycasts = true;

        selectedSuspect = null;
    }

    private void OnAccuseClicked()
    {
        if (isAccusing || selectedSuspect == null ||
            caseManager.isCaseClosed)
        {
            return;
        }

#if UNITY_EDITOR

        LocalInvestigationService service =
            LocalInvestigationService.Instance;

        if (service == null || !service.IsInitilaized)
        {
            Debug.LogError("Local investigation unavailable.");
            return;
        }

        if (CaseAPIService.Instance != null &&
            CaseAPIService.Instance.LiveRequested)
        {
            Debug.LogWarning("Live accusation is not connected yet.");
            return;
        }

        isAccusing = true;

        SolutionData result = service.Accuse(selectedSuspect.id);

        if (result == null)
        {
            Debug.LogWarning("Accusation rejected.");
            isAccusing = false;
            return;
        }

        caseManager.SetInvestigation(service.GetInvestigation());

        if (!caseManager.isCaseClosed)
        {
            Debug.LogError("Failed to store accusation result.");
            isAccusing = false;
            return;
        }

        AccuseButton.interactable = false;
        ReturnButton.interactable = false;

        DisplayAccusationResult(result);

#else

    Debug.LogWarning("Live accusation is not connected yet.");

#endif
    }

    private void DisplayAccusationResult(SolutionData result)
    {
        Debug.Log("===== ACCUSATION RESULT =====");

        Debug.Log("Accused ID: " + result.accused_id);
        Debug.Log("Culprit ID: " + result.culprit_id);

        Debug.Log(result.correct ? "VICTORY" : "DEFEAT");

        Debug.Log("Explanation: " + result.explanation);

        Debug.Log("Timeline: " + result.actual_sequence);

        if (result.evidence_ids != null)
        {
            Debug.Log("Evidence: " +
                string.Join(", ", result.evidence_ids));
        }

        Debug.Log("Case closed: " + caseManager.isCaseClosed);
    }

    public void OpencaseFile()
    {
        caseManager.returnToAccusation = true;
        UnityEngine.SceneManagement.SceneManager.LoadScene("CaseIntroduction");
    }
}
