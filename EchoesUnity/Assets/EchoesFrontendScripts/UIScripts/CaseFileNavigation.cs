using UnityEngine;
using UnityEngine.UI;

public class CaseFileNavigation : MonoBehaviour
{
    [Header("Panels")]
    [SerializeField] private CanvasGroup overViewPanel;
    [SerializeField] private CanvasGroup evidencePanel;
    [SerializeField] private CanvasGroup suspectPanel;

    [Header("Navigation Buttons")]
    [SerializeField] private Button nextButton;
    [SerializeField] private Button prevButton;
    [SerializeField] private Button continueInvestigationButton;

    [Header("Display Controllers")]
    [SerializeField] private EvidenceDisplayController evidenceController;
    [SerializeField] private SuspectDisplayController suspectController;

    private int currentPage;
    private bool navEnabled = false;
    private int EvidenceCount => evidenceController.EvidenceCount;
    private int SuspectCount => suspectController.SuspectCount;

    private int TotalPages => 1 + EvidenceCount + SuspectCount;

    private CaseManager caseManager;

    void Awake()
    {
        caseManager = CaseManager.Instance;
    }

    private void Start()
    {
        SetPage(0);
    }
    public void EnableNavigation()
    {
        navEnabled = true;
        SetPage(0);
    }
    public void Next()
    {
        if(!navEnabled) return;

        if (currentPage < TotalPages - 1)
            SetPage(currentPage + 1);
    }

    public void Previous()
    {
        if(!navEnabled) return;
        if (currentPage > 0)
            SetPage(currentPage - 1);
    }

    private void SetPage(int page)
    {
        currentPage = page;

        bool isOverview = currentPage == 0;

        bool isEvidence = currentPage >= 1 &&
                          currentPage <= EvidenceCount;

        bool isSuspect = currentPage > EvidenceCount &&
                         currentPage < TotalPages;

        SetPanel(overViewPanel, isOverview);
        SetPanel(evidencePanel, isEvidence);
        SetPanel(suspectPanel, isSuspect);

        if (isEvidence)
        {
            int evidenceIndex = currentPage - 1;
            evidenceController.DisplayEvidence(evidenceIndex);
        }

        if (isSuspect)
        {
            int suspectIndex = currentPage - 1 - EvidenceCount;
            suspectController.DisplaySuspect(suspectIndex);
        }

        prevButton.gameObject.SetActive(navEnabled &&currentPage > 0);

        nextButton.gameObject.SetActive(
            navEnabled &&
            currentPage < TotalPages - 1
        );

        continueInvestigationButton.gameObject.SetActive(
            navEnabled &&
            isSuspect && currentPage == TotalPages - 1
        );
    }

    private void SetPanel(CanvasGroup panel, bool visible)
    {
        panel.alpha = visible ? 1 : 0;
        panel.interactable = visible;
        panel.blocksRaycasts = visible;
    }

    public void ContinueInvestigation()
    {
        if(caseManager.returnToAccusation)
        {
            UnityEngine.SceneManagement.SceneManager.LoadScene("AccusationScene");
        }
        else
        {
            UnityEngine.SceneManagement.SceneManager.LoadScene("Interrogation");
        }
    }
}
