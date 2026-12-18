using System;

[Serializable]
public class InvestigationData
{
    public JournalEntryData[] journal;
    public AvailableQuestionsData available;
    public AdditionalDetailsData additional_details;
    public SolutionData solution;
}