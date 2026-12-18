using System;

[Serializable]
public class AdditionalDetailsData
{
    public string suspect_1;
    public string suspect_2;
    public string suspect_3;
    public string suspect_4;
    public string suspect_5;

    public string GetDetails(string suspectId)
    {
        return suspectId switch
        {
            "suspect_1" => suspect_1,
            "suspect_2" => suspect_2,
            "suspect_3" => suspect_3,
            "suspect_4" => suspect_4,
            "suspect_5" => suspect_5,
            _ => string.Empty
        };
    }
}