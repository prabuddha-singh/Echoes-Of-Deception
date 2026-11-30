
using UnityEngine;
using UnityEngine.UI;

public class PolaroidPreviewController : MonoBehaviour
{
    [Header("Polaroid Buttons")]
    [SerializeField] private Button victimButton;
    [SerializeField] private Button evidenceButton;
    [SerializeField] private Button suspectButton;
    [SerializeField] private Button EvidenceButton;

    [Header("Polaroid Photos")]
    [SerializeField] private Image victimPhoto;
    [SerializeField] private Image evidencePhoto;
    [SerializeField] private Image suspectPhoto;
    [SerializeField] private Image EvidencePhoto;

    [Header("Preview")]
    [SerializeField] private GameObject previewPanel;
    [SerializeField] private CanvasGroup previewCanvasGroup;
    [SerializeField] private Image enlargedPhoto;
    [SerializeField] private Button closeButton;

    private void Start()
    {
        Debug.Log("Started");
        victimButton.onClick.AddListener(() => ShowPhoto(victimPhoto));
        evidenceButton.onClick.AddListener(() => ShowPhoto(evidencePhoto));
        suspectButton.onClick.AddListener(() => ShowPhoto(suspectPhoto));
        EvidenceButton.onClick.AddListener(() => ShowPhoto(evidencePhoto));

        closeButton.onClick.AddListener(ClosePreview);
        Debug.Log("Listeners assigned");

        previewPanel.SetActive(false);
    }

    private void ShowPhoto(Image source)
    {
        Debug.Log("Clicked");
        if (source == null || source.sprite == null)
            return;

        enlargedPhoto.sprite = source.sprite;

        previewPanel.SetActive(true);

        previewCanvasGroup.alpha = 1;
        previewCanvasGroup.interactable = true;
        previewCanvasGroup.blocksRaycasts = true;
    }

    private void ClosePreview()
    {
        previewPanel.SetActive(false);
    }
}
