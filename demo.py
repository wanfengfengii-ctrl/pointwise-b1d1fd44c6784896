from incident import run


def main():
    for case in ('half-page', 'complete'):
        print('实跑整理暂停、强停与原目录重开：', case, flush=True)
        run(case, False, True)


if __name__ == '__main__':
    main()
