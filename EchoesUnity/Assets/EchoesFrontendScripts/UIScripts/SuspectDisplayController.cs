using UnityEngine;
using UnityEngine.UI;
using TMPro;

public class SuspectDisplayController : MonoBehaviour
{
    [Header("Case Image Library")]
    [SerializeField] private CaseImageLibrary imageLibrary;

    [Header("Suspect UI")]
    [SerializeField] private Image suspectPhoto;
    [SerializeField] private TMP_Text suspectName;
    [SerializeField] private TMP_Text suspectProfile;
    [SerializeField] private TMP_Text suspectAlibi;
    [SerializeField] private TMP_Text suspectAdditionalDetails;

    private SuspectData[] suspects => CaseManager.Instance?.CurrentCase?.suspects;

    private int currentSuspectIndex;

    public int SuspectCount => suspects?.Length ?? 0;

    public Sprite CurrentSuspectImage => suspectPhoto.sprite;

    private void Start()
    {
        if (SuspectCount > 0) DisplaySuspect(0);
    }

    public void DisplaySuspect(int index)
    {
        if (index < 0 || index >= SuspectCount)
            return;

        currentSuspectIndex = index;

        SuspectData suspect = suspects[index];

        suspectPhoto.sprite = imageLibrary.GetSuspectImage(suspect.image_id);
        suspectName.text = suspect.name;
        suspectProfile.text = suspect.profile;
        suspectAlibi.text = suspect.alibi;
        suspectAdditionalDetails.text = "";
    }
}
