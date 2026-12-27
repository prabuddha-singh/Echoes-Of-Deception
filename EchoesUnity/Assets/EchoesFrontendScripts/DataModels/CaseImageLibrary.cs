using System;
using UnityEngine;

[Serializable]
public class ImageEntry
{
    public string image_id;
    public Sprite image;
}

[Serializable]
public class InterrogationImageEntry
{
    public string image_id;

    public Sprite nervous;
    public Sprite neutral;
    public Sprite confident;
}

[CreateAssetMenu(fileName = "CaseImageLibrary", menuName = "Echoes of Deception/CaseImageLibrary")]
public class CaseImageLibrary : ScriptableObject
{
    [Header("Victime Images")]
    [SerializeField] private ImageEntry[] victimImages;

    [Header("Suspect Images")]
    [SerializeField] private ImageEntry[] suspectImages;

    [Header("Interrogation Images")]
    [SerializeField] private InterrogationImageEntry[] interrogationImages;
    [SerializeField] private Sprite interrogationFallback;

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

    public Sprite GetInterrogationImage(string imageId, string emotion="nuetral")
    {
        if(interrogationImages != null && !string.IsNullOrWhiteSpace(imageId))
        {
            foreach(InterrogationImageEntry entry in interrogationImages)
            {
                if(entry == null || entry.image_id != imageId) continue;

                Sprite selectedImage = null;

                switch(emotion.Trim().ToLowerInvariant()){
                    case "confident":
                      selectedImage = entry.confident;
                      break;
                    case "nervous":
                       selectedImage = entry.nervous;
                       break;
                    default:
                       selectedImage = entry.neutral;
                       break;
                }

                if(selectedImage != null) return selectedImage;
                if(entry.neutral != null) return entry.neutral;

                break;
            }
        }

        Debug.Log("No matching images found for image id provided");
        return interrogationFallback;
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
