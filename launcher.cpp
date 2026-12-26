#include <windows.h>
#include <string>

int WINAPI wWinMain(HINSTANCE, HINSTANCE, PWSTR, int) {
    wchar_t exe[MAX_PATH];
    GetModuleFileNameW(nullptr, exe, MAX_PATH);

    std::wstring dir(exe);
    dir = dir.substr(0, dir.find_last_of(L"\\/"));

    std::wstring cmd =
    	L"\"" + dir + L"\\python\\pythonw.exe\" \"" +
    	dir + L"\\student_pick.py\"";

    STARTUPINFOW si{ sizeof(si) };
    PROCESS_INFORMATION pi{};

    if (!CreateProcessW(
            nullptr, &cmd[0], nullptr, nullptr, FALSE,
            CREATE_NO_WINDOW, nullptr, dir.c_str(), &si, &pi)) {
        MessageBoxW(nullptr, L"启动失败：找不到 python\\pythonw.exe 或 pick_student.py",
                    L"错误", MB_OK | MB_ICONERROR);
        return 1;
    }

    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
    return 0;
}