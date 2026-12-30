package com.jarvis.assistant;

import static org.junit.Assert.*;
import org.junit.Test;

public class PersonaTest {
    @Test
    public void boyGetsFridayFemaleBoss() {
        Persona p = Persona.build("boy", "", "normal");
        assertEquals("F.R.I.D.A.Y.", p.assistantName);
        assertEquals("female", p.personaGender);
        assertEquals("Boss", p.honorific);
        assertEquals("#00E5FF", p.accentColor);
    }

    @Test
    public void girlGetsJarvisMaleMaam() {
        Persona p = Persona.build("girl", "", "serious");
        assertEquals("J.A.R.V.I.S.", p.assistantName);
        assertEquals("male", p.personaGender);
        assertEquals("Ma'am", p.honorific);
        assertEquals("#FFD54F", p.accentColor);
    }

    @Test
    public void customNameAndInvalidMoodFallback() {
        Persona p = Persona.build("girl", "Nova", "bogus");
        assertEquals("Nova", p.assistantName);
        assertEquals("Ma'am", p.honorific);
        assertEquals("normal", p.mood);
    }

    @Test
    public void unknownGenderStaysNeutralNeverSirOrMaam() {
        Persona p = Persona.build("unknown", "", "normal", "Sushant");
        assertEquals("neutral", p.personaGender);
        assertEquals("Sushant", p.honorific);
        assertTrue(p.buildSystemPrompt("").contains("NEVER say 'Sir', 'Boss', or 'Ma'am'"));
    }
}
