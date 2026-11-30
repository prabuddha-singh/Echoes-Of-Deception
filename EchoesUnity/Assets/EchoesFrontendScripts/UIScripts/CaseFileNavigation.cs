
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

    [Header("Controllers")]
    [SerializeField] private EvidenceDisplayController evidenceController;

    private int currentPage = 0;

    private int EvidenceCount => evidenceController.EvidenceCount;

    private int TotalPages => 1 + EvidenceCount + 1;

    private void Start()
    {
        SetPage(0);
    }

    public void Next()
    {
        if (currentPage < TotalPages - 1)
            SetPage(currentPage + 1);
    }

    public void Previous()
    {
        if (currentPage > 0)
            SetPage(currentPage - 1);
    }

    private void SetPage(int page)
    {
        currentPage = page;

        bool isOverview = currentPage == 0;
        bool isEvidence = currentPage >= 1 &&
                          currentPage <= EvidenceCount;
        bool isSuspect = currentPage > EvidenceCount;

        SetPanel(overViewPanel, isOverview);
        SetPanel(evidencePanel, isEvidence);
        SetPanel(suspectPanel, isSuspect);

        if (isEvidence)
        {
            int evidenceIndex = currentPage - 1;
            evidenceController.DisplayEvidence(evidenceIndex);
        }

        prevButton.gameObject.SetActive(currentPage > 0);

        nextButton.gameObject.SetActive(
            currentPage < TotalPages - 1
        );

        continueInvestigationButton.gameObject.SetActive(
            isSuspect && currentPage == TotalPages - 1
        );
    }

    private void SetPanel(CanvasGroup panel, bool visible)
    {
        panel.alpha = visible ? 1 : 0;
        panel.interactable = visible;
        panel.blocksRaycasts = visible;
    }
}
