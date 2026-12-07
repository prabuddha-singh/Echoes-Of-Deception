using System;
using UnityEngine;

[Serializable]
public class ImageEntry
{
    public string image_id;
    public Sprite image;
}

[CreateAssetMenu(fileName = "CaseImageLibrary", menuName = "Echoes of Deception/CaseImageLibrary")]
public class CaseImageLibrary : ScriptableObject
{
    [Header("Victime Images")]
    [SerializeField] private ImageEntry[] victimImages;

    [Header("Suspect Images")]
    [SerializeField] private ImageEntry[] suspectImages;

    [Header("Evidence Images")]
    [SerializeField] private ImageEntry[] evidenceImages;

    [Header("Fallback Images")]
    [SerializeField] private Sprite fallbackImages;

    public Sprite GetVictimImage(string imageId)
    {
        if (victimImages != null && victimImages.Length > 0)
        {
            if (victimImages[0] != null && victimImages[0].image != null)
                return victimImages[0].image;
        }

        return fallbackImages;
    }
    public Sprite GetSuspectImage(string imageId)
    {
        return FindImage(suspectImages, imageId);
    }
    public Sprite GetEvidenceImage(string imageId)
    {
        return FindImage(evidenceImages, imageId);
    }

    private Sprite FindImage(ImageEntry[] entries, string imageId)
    {
        if (entries != null && !string.IsNullOrWhiteSpace(imageId))
        {
            foreach (ImageEntry entry in entries)
            {
                if (entry != null && entry.image_id == imageId && entry.image != null)
                {
                    return entry.image;
                }
            }
        }
        Debug.LogWarning($"Image with ID '{imageId}' not found in the provided entries.");
        return fallbackImages;
    }

}
