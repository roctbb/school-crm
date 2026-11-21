import {computed, ref, watch} from 'vue';

const STORAGE_KEY = 'crm_theme';
const systemTheme = window.matchMedia('(prefers-color-scheme: dark)');
const systemIsDark = ref(systemTheme.matches);

function normalizeTheme(value) {
    return value === 'light' || value === 'dark' ? value : 'system';
}

function readThemePreference() {
    try {
        return normalizeTheme(localStorage.getItem(STORAGE_KEY));
    } catch {
        return 'system';
    }
}

export const themePreference = ref(readThemePreference());
export const isDarkTheme = computed(() => themePreference.value === 'system'
    ? systemIsDark.value
    : themePreference.value === 'dark');

watch(isDarkTheme, dark => {
    document.documentElement.dataset.bsTheme = dark ? 'dark' : 'light';
}, {immediate: true, flush: 'sync'});

systemTheme.addEventListener('change', event => {
    systemIsDark.value = event.matches;
});

window.addEventListener('storage', event => {
    if ((event.key === STORAGE_KEY || event.key === null) && event.storageArea === localStorage) {
        themePreference.value = normalizeTheme(event.newValue);
    }
});

export function setThemePreference(value) {
    themePreference.value = normalizeTheme(value);
    try {
        localStorage.setItem(STORAGE_KEY, themePreference.value);
    } catch {
        // The selection still applies in the current tab.
    }
}
