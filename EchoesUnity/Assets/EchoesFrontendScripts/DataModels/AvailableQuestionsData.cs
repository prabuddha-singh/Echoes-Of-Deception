using System;

[Serializable]
public class AvailableQuestionsData
{
    public SuspectRoundData suspect_1;
    public SuspectRoundData suspect_2;
    public SuspectRoundData suspect_3;
    public SuspectRoundData suspect_4;
    public SuspectRoundData suspect_5;

    public SuspectRoundData GetRound(string suspectId)
    {
        return suspectId switch
        {
            "suspect_1" => suspect_1,
            "suspect_2" => suspect_2,
            "suspect_3" => suspect_3,
            "suspect_4" => suspect_4,
            "suspect_5" => suspect_5,
            _ => null
        };
    }
}