
using UnityEngine;
using UnityEngine.UI;
using TMPro;
using System;

[Serializable]
public class EvidenceEntry
{
    public string id;
    public string name;
    public string location;
    [TextArea(2, 3)] public string description;
    [TextArea(2, 3)] public string observation;
    [TextArea(2, 3)] public string relevance;
    public Sprite image;
}

public class EvidenceDisplayController : MonoBehaviour
{
    [Header("Image Library")]
    [SerializeField] private CaseImageLibrary imageLibrary;

    private ClueData[] evidenceItems => CaseManager.Instance?.CurrentCase?.clues;

    [Header("Evidence UI")]
    [SerializeField] private Image evidencePhoto;
    [SerializeField] private TMP_Text evidenceTitle;
    [SerializeField] private TMP_Text evidenceLocation;
    [SerializeField] private TMP_Text evidenceDescription;
    [SerializeField] private TMP_Text evidenceObservation;
    [SerializeField] private TMP_Text evidenceRelevance;

    private int currentEvidenceIndex;

    public int EvidenceCount => evidenceItems?.Length ?? 0;
    public Sprite CurrentEvidenceImage => evidencePhoto.sprite;
    private void Start()
    {
        if (EvidenceCount > 0)
        {
            DisplayEvidence(0);
        }
    }

    public void DisplayEvidence(int index)
{
    if (index < 0 || index >= EvidenceCount)
        return;

    currentEvidenceIndex = index;

    ClueData item = evidenceItems[index];

    evidencePhoto.sprite = imageLibrary.GetEvidenceImage(item.image_id);

    evidenceTitle.text = item.name;
    evidenceLocation.text = "Location: " + item.location;
    evidenceDescription.text = item.description;
    evidenceObservation.text = item.observation;
    evidenceRelevance.text = item.relevance;
}

    public void NextEvidence()
    {
        if (currentEvidenceIndex < evidenceItems.Length - 1)
            DisplayEvidence(currentEvidenceIndex + 1);
    }

    public void PreviousEvidence()
    {
        if (currentEvidenceIndex > 0)
            DisplayEvidence(currentEvidenceIndex - 1);
    }
}
